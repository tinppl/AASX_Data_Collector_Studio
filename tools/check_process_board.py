"""Run with python tools/check_process_board.py after pip install playwright
and playwright install chromium (or use a system chromium executable).
Uses only a temporary factory and a loopback server. No device or collector jobs.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import asset_workspace
import server


def seed(directory):
    revision = asset_workspace.request(directory, "GET", {})["revision"]
    factory = asset_workspace.request(directory, "POST", dict(
        op="create-factory", company="가상 기업", name="공정판 검증 공장", revision=revision
    ), directory=True)["focus"]
    state = asset_workspace.request(directory, "GET", {}, factory_id=factory)

    def change(op="create", **fields):
        nonlocal state
        body = dict(op=op, revision=state["revision"], **fields)
        state = asset_workspace.request(directory, "POST", body, factory_id=factory)
        return state["focus"]

    line = change(name="가열 라인", kind="생산라인")
    plc = change(name="제어반", kind="PLC", parent=line)
    change(name="온도 센서", kind="센서", parent=plc, slot="A1")
    change(name="통신 모듈", kind="통신 모듈", parent=plc, slot="A2")
    pump = change(name="이송 펌프", kind="펌프", parent=line)
    tank = change(name="저장 탱크", kind="탱크", parent=line)
    change("save-flow", **{"from": pump, "to": tank}, condition="이송")
    change("link", id=plc, other=pump, relation="포트 연결", **{"from": "A", "to": "B"})
    return factory, line, plc


def check(page, url, line, plc):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(4000)
    page.goto(url)
    mode = page.get_by_label("공정판 보기")
    search = page.get_by_label("공정판 검색")
    canvas = page.locator(".pb-viewport")
    drawer = page.locator("#drawer")

    def ready():
        expect(page.locator(".pb-status")).to_be_empty()

    def layout():
        return page.locator(".pb-plane").evaluate_all("""planes => planes.map(plane => [
          plane.style.transform, [plane.getBoundingClientRect().left, plane.getBoundingClientRect().top],
          Object.fromEntries([...plane.querySelectorAll('.pb-card')].map(card =>
            [card.dataset.assetId, [card.style.left, card.style.top]]))
        ])""")

    def click(text):
        page.get_by_text(text, exact=True).click()

    def submit(text):
        drawer.get_by_text(text, exact=True).click()
        expect(drawer).not_to_be_visible()
        ready()

    ready()
    assert canvas.bounding_box()["height"] >= 580
    page.get_by_label("축소", exact=True).click()
    canvas.press("ArrowLeft")
    initial = layout()
    click("온도 센서")
    click("공정판에 따로 표시")
    current = layout()
    assert current[0][:2] == initial[0][:2]
    assert initial[0][2].items() <= current[0][2].items()
    sensor = page.locator(".pb-card").filter(has_text="온도 센서")
    box = sensor.bounding_box()
    assert box["x"] + box["width"] <= canvas.bounding_box()["width"]
    click("상위 설비 카드 안에 표시")
    assert layout() == initial
    page.locator(".pb-info-top button").click()
    search.fill("없는 설비")
    expect(page.locator(".pb-empty")).to_be_visible()
    search.fill("")
    assert layout() == initial
    page.locator(".pb-links summary").click()
    page.locator(".pb-links button").filter(has_text="포트 연결").click()
    click("연결 편집")
    drawer.get_by_label("시작 지점").fill("C")
    submit("저장")
    assert layout() == initial
    page.locator(".pb-info-top button").click()

    mode.select_option("flow")
    canvas.press("ArrowDown")
    before = layout()
    page.locator(".pb-links summary").click()
    page.locator(".pb-links button").filter(has_text="이송").click()
    click("흐름 편집")
    drawer.get_by_label("분기 조건").fill("공정 검토")
    drawer.get_by_label("도착 설비").select_option(drawer.get_by_label("출발 설비").input_value())
    drawer.get_by_text("흐름 저장", exact=True).click()
    expect(drawer.get_by_role("alert")).to_contain_text("같은 설비")
    expect(drawer.get_by_label("분기 조건")).to_have_value("공정 검토")
    assert layout() == before
    drawer.get_by_label("도착 설비").select_option(plc)
    submit("흐름 저장")
    assert layout() == before
    page.reload()
    ready()
    assert layout() == before

    mode.select_option("split")
    canvas.first.press("ArrowLeft")
    canvas.last.press("ArrowRight")
    before = layout()
    page.locator(".pb-component-label").filter(has_text="온도 센서").first.click()
    click("공정판에 따로 표시")
    for old, new in zip(before, layout()):
        assert old[:2] == new[:2] and old[2].items() <= new[2].items()
    click("상위 설비 카드 안에 표시")
    page.locator(".pb-info-top button").click()

    mode.select_option("overview")
    scope = page.get_by_label("라인 또는 독립 설비")
    scope.select_option(line)
    canvas.press("ArrowUp")
    before = layout()
    click("온도 센서")
    click("상위 설비 변경")
    drawer.get_by_label("상위 자산").select_option("")
    expect(drawer.locator(".board-route")).to_contain_text("독립")
    submit("위치 저장")
    expect(scope).to_have_value(line)
    expect(page.get_by_text("설비 위치로 이동")).to_be_visible()
    assert layout() == before

    page.route("**/api/platform/processes?*", lambda route: route.abort(), times=1)
    page.reload()
    click("다시 불러오기")
    ready()
    assert layout() == before
    page.locator(".pb-wide-toggle").click()
    expect(page.locator(".rail")).not_to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".rail")).to_be_visible()
    for width in (320, 390, 768, 1024, 1366, 1920):
        page.set_viewport_size({"width": width, "height": 800})
        for view in ("overview", "split"):
            mode.select_option(view)
            assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                document.documentElement.scrollHeight <= innerHeight"""), (width, view)
    for label in ("공장 홈", "자산 대장", "데이터 연결", "수집 현황"):
        page.locator(".factory-sections").get_by_text(label, exact=True).click()
        expect(page.locator(".factory-bar [aria-current]")).to_have_text(label)
    assert not errors, errors


def check_example(page, base_url):
    page.goto(base_url + '/#/factories')
    button = page.get_by_role('button', name='예시 공장 불러오기')
    expect(button).to_be_enabled()
    with page.expect_download() as download:
        page.get_by_role('link', name='예시 AASX를 다운로드').click()
    assert download.value.suggested_filename == 'process-board-factory.aasx'
    assert download.value.path().read_bytes().startswith(b'PK')

    directory = '**/api/assets/factories'
    page.route(directory, lambda route: route.fulfill(status=503, json={'error': '다시 불러올 수 있습니다.'}), times=1)
    button.click()
    expect(page.get_by_role('alert')).to_have_text('다시 불러올 수 있습니다.')
    expect(button).to_be_enabled()
    button.click()
    view = page.get_by_role('combobox', name='공정판 보기')
    expect(view).to_have_value('flow')
    scope = page.get_by_role('combobox', name='라인 또는 독립 설비')
    expect(scope).to_have_value('')
    for name in ('프레스 라인', '조립 라인', '검사/포장 라인'):
        expect(page.locator('.pb-band').get_by_role('button', name=name, exact=True)).to_be_in_viewport()
    expect(page.locator('.pb-edge.flow').get_by_text('합격', exact=True)).to_be_in_viewport()
    expect(page.locator('.pb-edge.flow').get_by_text('불합격', exact=True)).to_be_in_viewport()
    url = page.url
    scope.select_option(label='검사/포장 라인')
    expect(page.locator('.pb-band.line-group')).to_have_count(1)
    page.reload()
    expect(scope.locator('option:checked')).to_have_text('검사/포장 라인')
    page.goto(base_url + '/#/factories')
    button.click()
    expect(view).to_have_value('flow')
    expect(scope).to_have_value('')
    assert page.url == url
    expect(page.locator('.pb-band.line-group')).to_have_count(3)
    page.set_viewport_size({'width': 390, 'height': 844})
    scope.select_option(label='검사/포장 라인')
    expect(page.get_by_role('button', name='검사/포장 라인', exact=True)).to_be_in_viewport()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.set_viewport_size({'width': 1366, 'height': 768})


def main():
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
        server.DATA = directory
        server.OUT = str(Path(directory, "output"))
        server.BACKUP = str(Path(directory, "backups"))
        server.CONFIG = str(Path(directory, "config.json"))
        server.ST.load()
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
            Thread(target=httpd.serve_forever, daemon=True).start()
            try:
                executable = os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE') or shutil.which('chromium')
                browser = playwright.chromium.launch(executable_path=executable)
                page = browser.new_page(viewport={"width": 1366, "height": 768})
                base_url = f"http://127.0.0.1:{httpd.server_port}"
                check_example(page, base_url)
                factory, line, plc = seed(directory)
                check(page, f'{base_url}/#/studio?board=1&factory={factory}', line, plc)
                browser.close()
            finally:
                httpd.shutdown()
                server.ST.shutdown()
    print("공정판 브라우저 검사 통과")


if __name__ == "__main__":
    main()
