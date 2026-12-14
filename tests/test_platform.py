"""Order isolation, source retention and explicit collector integration."""
import base64
import copy
import http.client
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import aas_service as aas
import platform_service as platform
import server
import test_aas_service as existing_tests
from test_aas_service import project


def process(name="열처리 온도 수집"):
    return {"customer": "가상 고객", "factory": "가상 1공장", "name": name, "stage": "inquiry"}


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = platform.Portfolio(self.temp.name)

    def test_move_one_value_preserves_other_and_rejects_stale_revision(self):
        p = self.store.create_process(process())
        a = self.store.create_asset(p["id"], "PLC")
        data = project()
        data["tags"].append(dict(data["tags"][0], name="second"))
        old = self.store.save_asset(a["id"], data, a["revision"], source_id="original")
        moved = self.store.move_measurement(a["id"], old["revision"], 0, "new")
        store = platform.Portfolio(self.temp.name)
        left, right = store.asset(a["id"]), store.asset(moved["id"])
        self.assertEqual(left["project"]["tags"], old["project"]["tags"][1:])
        self.assertEqual(left["project"]["connection"], old["project"]["connection"])
        self.assertEqual(left["source_equipment_id"], "original")
        self.assertEqual(right["source_equipment_id"], "new")
        self.assertEqual(right["project"]["tags"][0]["address"], "")
        self.assertEqual(right["project"]["asset"], left["project"]["asset"])
        with self.assertRaises(aas.AasError):
            store.move_measurement(a["id"], old["revision"], 0, "new")

    def test_two_factories_and_multiple_assets_survive_restart(self):
        p1 = self.store.create_process(process())
        p2 = self.store.create_process(dict(process(), factory="가상 2공장"))
        a1 = self.store.create_asset(p1["id"], "PLC 1")
        a2 = self.store.create_asset(p1["id"], "PLC 2")
        a3 = self.store.create_asset(p2["id"], "PLC 3")
        self.store.save_asset(a1["id"], project(), a1["revision"])
        restarted = platform.Portfolio(self.temp.name)
        result = restarted.summary({})["processes"]
        self.assertEqual([len(p["assets"]) for p in result], [2, 1])
        project_with_ids = self.store.asset(a1["id"])["project"]
        self.assertEqual(restarted.asset(a1["id"])["project"], project_with_ids)
        self.assertEqual(project_with_ids["asset"]["name"], "냉각수 유량계")
        self.assertEqual(restarted.asset(a2["id"])["project"]["asset"]["name"], "PLC 2")
        self.assertEqual(restarted.asset(a3["id"])["project"]["asset"]["name"], "PLC 3")

    def test_stale_updates_and_unknown_ids_do_not_modify_other_assets(self):
        p = self.store.create_process(process())
        a = self.store.create_asset(p["id"], "PLC")
        fresh = self.store.save_asset(a["id"], project(), a["revision"])
        with self.assertRaises(aas.AasError):
            self.store.save_asset(a["id"], aas.initial_project(), a["revision"])
        self.assertEqual(self.store.asset(a["id"])["project"], fresh["project"])
        self.store.update_process(p["id"], dict(process(), stage="survey"), p["revision"])
        with self.assertRaises(aas.AasError):
            self.store.update_process(p["id"], process(), p["revision"])
        for aid in ("../project.json", None, "missing"):
            with self.assertRaises(aas.AasError):
                self.store.asset(aid)

    def test_legacy_draft_migrates_once_without_changing_identifiers(self):
        original = aas.ProjectStore(self.temp.name).save(project(), None)
        summary = self.store.summary({})
        a = summary["processes"][0]["assets"][0]
        self.assertEqual(self.store.asset(a["id"])["project"], original["project"])
        self.assertEqual(len(self.store.summary({})["processes"]), 1)
        self.assertEqual(aas.ProjectStore(self.temp.name).load(), original)

    def test_upload_original_and_mapping_are_retained_without_device_io(self):
        p = self.store.create_process(process())
        a = self.store.create_asset(p["id"], "PLC")
        data = aas.package(project())
        raw = {"filename": "가상.aasx", "content": base64.b64encode(data).decode(), "revision": a["revision"]}
        with patch.object(server, "make_client", side_effect=AssertionError("unexpected I/O")):
            doc = self.store.import_asset(a["id"], raw)
        self.assertEqual(self.store.source(a["id"]), ("가상.aasx", data))
        self.assertEqual(len(self.store.summary({})["processes"][0]["assets"]), 1)
        self.assertFalse(self.store.summary({})["processes"][0]["assets"][0]["configured"])
        edited = copy.deepcopy(doc["project"])
        edited["asset"]["name"] = "Edited"
        self.store.save_asset(a["id"], edited, doc["revision"])
        self.assertEqual(platform.Portfolio(self.temp.name).source(a["id"])[1], data)
        raw["revision"] = doc["revision"]
        with self.assertRaises(aas.AasError):
            self.store.import_asset(a["id"], raw)

    def test_external_aas_requires_shell_selection_and_retains_only_identity(self):
        p = self.store.create_process(process())
        a = self.store.create_asset(p["id"], "PLC")
        env = aas.environment(project())
        env["submodels"] = []
        env["assetAdministrationShells"][0]["submodels"] = []
        data = json.dumps(env).encode()
        raw = {"filename": "external.json", "content": base64.b64encode(data).decode(), "revision": a["revision"]}
        with self.assertRaises(aas.AasError):
            self.store.import_asset(a["id"], raw)
        raw["shell_id"] = env["assetAdministrationShells"][0]["id"]
        doc = self.store.import_asset(a["id"], raw)
        self.assertEqual(doc["project"]["asset"]["aas_id"], raw["shell_id"])
        self.assertEqual(doc["project"]["connection"]["protocol"], "unknown")
        self.assertEqual(doc["project"]["tags"], [])

    def test_invalid_intake_and_upload_preserve_existing_records(self):
        for raw in ({}, {"customer": []}, dict(process(), due_date="2026-02-30"), dict(process(), stage=[])):
            with self.assertRaises(aas.AasError):
                self.store.create_process(raw)
        p = self.store.create_process(process())
        a = self.store.create_asset(p["id"], "PLC")
        with self.assertRaises(aas.AasError):
            self.store.import_asset(a["id"], {"filename": "bad.aasx", "content": "!", "revision": a["revision"]})
        self.assertEqual(self.store.asset(a["id"])["project"], a["project"])
        self.assertIsNone(self.store.asset(a["id"])["source"])


class PlatformApiTests(unittest.TestCase):
    setUp = existing_tests.ApiTests.setUp

    def call(self, method, name, body=None, key=None):
        return server.api(method, "/api/platform/" + name, {"id": [key]}, body)

    def new_asset(self, name):
        p = self.call("POST", "processes", process(name))
        a = self.call("POST", "assets", {"process_id": p["id"], "name": name})
        return self.call("PUT", "asset", {"project": self.shared, "revision": a["revision"]}, a["id"])

    def test_factory_aasx_intake_restores_identity_and_mapping_without_applying(self):
        factory = server.api("POST", "/api/assets/factories", {}, {
            "op": "create-factory", "name": "검증 공장", "company": "검증 기업", "revision": 0,
        })
        scope = {"factory": [factory["focus"]]}
        spec = project()
        spec["asset"]["location"] = "검증 라인"
        spec["tags"][0]["factor"] = 0.1
        upload = {"filename": "mapped.aasx", "content": base64.b64encode(aas.package(spec)).decode()}
        preview = server.api("POST", "/api/assets/preview", scope, upload)
        self.assertEqual(preview["shells"][0]["name"], spec["asset"]["name"])
        self.assertEqual(preview["shells"][0]["mapping_count"], 1)
        config_before = copy.deepcopy(server.ST.raw)
        imported = server.api("POST", "/api/assets/workspace", scope, dict(
            upload, op="import", revision=factory["revision"], selected=[spec["asset"]["aas_id"]],
        ))
        equipment = imported["assets"][0]
        self.assertEqual(equipment["name"], spec["asset"]["name"])
        for field in ("manufacturer", "model", "serial", "location"):
            self.assertEqual(equipment["fields"][field], spec["asset"][field])
        summary = server.api("GET", "/api/platform/processes", scope, None)
        draft = summary["processes"][0]["assets"][0]
        draft_scope = dict(scope, id=[draft["id"]])
        restored = server.api("GET", "/api/platform/asset", draft_scope, None)
        self.assertEqual(restored["source_equipment_id"], equipment["id"])
        self.assertEqual(restored["project"], spec)
        plan = server.api("POST", "/api/platform/plan", draft_scope, {"revision": restored["revision"]})
        self.assertTrue(plan["can_apply"])
        self.assertEqual(server.ST.raw, config_before)

    def test_draft_read_checks_scope_revision_and_selected_mapping_only(self):
        factory = server.api("POST", "/api/assets/factories", {}, {
            "op": "create-factory", "name": "검증 공장", "company": "검증 기업", "revision": 0,
        })
        scope = {"factory": [factory["focus"]]}
        spec = project()
        upload = {"filename": "mapped.aasx", "content": base64.b64encode(aas.package(spec)).decode()}
        server.api("POST", "/api/assets/workspace", scope, dict(
            upload, op="import", revision=factory["revision"], selected=[spec["asset"]["aas_id"]],
        ))
        asset = server.api("GET", "/api/platform/processes", scope, None)["processes"][0]["assets"][0]
        scope["id"] = [asset["id"]]
        spec["tags"] = [dict(spec["tags"][0], type="u16", factor=2, offset=1),
                        dict(name="Unmapped", label="미완성", address="", type="")]
        config_before = copy.deepcopy(server.ST.raw)
        client = Mock()
        client.read.return_value = [7]
        with patch.object(server, "make_client", return_value=client) as make_client:
            saved = server.api("PUT", "/api/platform/asset", scope, {
                "project": spec, "revision": asset["revision"],
            })
            body = {"revision": saved["revision"], "tag": "FlowRate", "draft": True}
            with self.assertRaises(server.ApiError):
                server.api("POST", "/api/platform/read", scope, dict(body, revision=asset["revision"]))
            with self.assertRaises(server.ApiError):
                server.api("POST", "/api/platform/read", {"id": scope["id"]}, body)
            with self.assertRaises(server.ApiError):
                server.api("POST", "/api/platform/read", scope, dict(body, tag="Unmapped"))
            with self.assertRaises(server.ApiError):
                server.api("POST", "/api/platform/read", scope, dict(body, draft=False))
            make_client.assert_not_called()
            with patch.object(server, "_trace", return_value={}):
                result = server.api("POST", "/api/platform/read", scope, body)
            self.assertTrue(result["ok"])
            self.assertEqual(result["value"], 15)
            self.assertEqual(make_client.call_args.args[0]["host"], "127.0.0.1")
            client.read.assert_called_once_with("holding", 0, 1)
            client.close.assert_called_once()
        self.assertEqual(server.ST.raw, config_before)
        self.assertIsNone(server.ST.runner)

    def test_reimport_restores_empty_draft_and_deleted_target_leaves_factory_summary(self):
        factory = server.api("POST", "/api/assets/factories", {}, {
            "op": "create-factory", "name": "검증 공장", "company": "검증 기업", "revision": 0,
        })
        scope = {"factory": [factory["focus"]]}
        spec = project()
        upload = {"op": "import", "filename": "mapped.aasx", "selected": [spec["asset"]["aas_id"]],
                  "content": base64.b64encode(aas.package(spec)).decode()}
        # Reproduce an asset imported before the application created connection drafts.
        with patch.object(platform.Portfolio, "factory_connection"):
            first = server.api("POST", "/api/assets/workspace", scope,
                               dict(upload, revision=factory["revision"]))
        equipment_id = first["focus"]
        draft_id = server.api("POST", "/api/platform/connection", scope,
                              {"equipment_id": equipment_id})["id"]
        draft_scope = dict(scope, id=[draft_id])
        blank = server.api("GET", "/api/platform/asset", draft_scope, None)
        self.assertEqual(blank["project"]["tags"], [])

        imported = server.api("POST", "/api/assets/workspace", scope,
                              dict(upload, revision=first["revision"]))
        restored = server.api("GET", "/api/platform/asset", draft_scope, None)
        self.assertEqual(restored["source_equipment_id"], equipment_id)
        self.assertEqual(restored["project"]["connection"], spec["connection"])
        self.assertEqual(restored["project"]["tags"], spec["tags"])
        summary = server.api("GET", "/api/platform/processes", scope, None)
        self.assertEqual([row["id"] for p in summary["processes"] for row in p["assets"]], [draft_id])

        server.api("POST", "/api/assets/workspace", scope,
                   {"op": "delete", "id": equipment_id, "revision": imported["revision"]})
        summary = server.api("GET", "/api/platform/processes", scope, None)
        self.assertEqual([row for p in summary["processes"] for row in p["assets"]], [])
        self.assertTrue(server.api("GET", "/api/platform/asset", draft_scope, None)["equipment_missing"])

    def test_factory_scope_for_assets_projects_and_source_mapping(self):
        def assets(method, name, body=None, **query):
            return server.api(method, "/api/assets/" + name, {key: [value] for key, value in query.items()}, body)

        def scoped(method, name, factory, body=None, key=None):
            return server.api(method, "/api/platform/" + name, {"id": [key], "factory": [factory]}, body)

        def make_factory(company):
            directory = assets("GET", "factories")
            return assets("POST", "factories", dict(op="create-factory", name="1공장",
                                                    company=company, revision=directory["revision"]))["focus"]

        def create(factory, kind):
            workspace = assets("GET", "workspace", factory=factory)
            return assets("POST", "workspace", dict(op="create", name="동명 설비", kind=kind,
                                                    revision=workspace["revision"]), factory=factory)["focus"]

        a, b = make_factory("가상기업 A"), make_factory("가상기업 B")
        tank, plc, foreign = create(a, "탱크"), create(a, "PLC"), create(b, "PLC")
        first = scoped("POST", "processes", a, dict(name="온도 수집"))
        second = scoped("POST", "processes", b, dict(name="온도 수집"))
        self.assertEqual([row["id"] for row in scoped("GET", "processes", b)["processes"]], [second["id"]])
        with self.assertRaises(server.ApiError):
            scoped("POST", "assets", a, dict(process_id=first["id"], equipment_id=foreign))
        draft = scoped("POST", "assets", a, dict(process_id=first["id"], equipment_id=tank))
        self.assertEqual(scoped("POST", "connection", a, dict(equipment_id=tank)), {"id": draft["id"]})
        default = scoped("POST", "connection", a, dict(equipment_id=plc))
        self.assertEqual(scoped("POST", "connection", a, dict(equipment_id=plc)), default)
        with self.assertRaises(server.ApiError):
            scoped("POST", "connection", a, dict(equipment_id=foreign))
        with self.assertRaises(server.ApiError):
            scoped("POST", "run", b, dict(jobs=["other_factory_job"]))
        with self.assertRaises(server.ApiError):
            scoped("GET", "asset", b, key=draft["id"])
        values = draft["project"]
        values["tags"] = [dict(name="Value_test", label="온도", address="", type="")]
        with self.assertRaises(server.ApiError):
            scoped("PUT", "asset", a, dict(project=values, revision=draft["revision"],
                                          source_equipment_id=foreign), draft["id"])
        saved = scoped("PUT", "asset", a, dict(project=values, revision=draft["revision"],
                                             source_equipment_id=plc), draft["id"])
        restored = scoped("GET", "asset", a, key=draft["id"])
        self.assertEqual(restored["source_equipment_id"], plc)
        self.assertEqual(restored["project"]["asset"]["asset_id"], tank)
        self.assertEqual(restored["project"]["tags"][0]["label"], "온도")
        self.assertFalse(aas.assess(saved["project"])["can_apply"])
        with self.assertRaises(server.ApiError):
            scoped("POST", "measurement", a, dict(revision=restored["revision"], index=0), draft["id"])
        disconnected = scoped("POST", "measurement", a, dict(
            revision=restored["revision"], index=0, source_id=""), draft["id"])
        self.assertEqual(disconnected["id"], draft["id"])
        detached = scoped("GET", "asset", a, key=draft["id"])
        self.assertEqual(detached["source_equipment_id"], "")
        self.assertEqual(detached["project"]["tags"][0]["label"], "온도")
        workspace = assets("GET", "workspace", factory=a)
        with self.assertRaises(server.ApiError):
            assets("POST", "workspace", dict(op="export", id=foreign, revision=workspace["revision"]), factory=a)
        with self.assertRaises(server.ApiError):
            assets("POST", "workspace", dict(op="link", id=tank, other=foreign, relation="제어 대상",
                                             revision=workspace["revision"]), factory=a)
        artifact = assets("POST", "workspace", dict(op="export", id=tank, revision=workspace["revision"]), factory=a)
        after = assets("POST", "workspace", dict(op="import", selected=[workspace["assets"][0]["shell"]],
                                                filename="tank.aasx", content=artifact["content"],
                                                revision=workspace["revision"]), factory=a)
        digest = after["assets"][0]["sources"][0]
        self.assertEqual(assets("GET", "workspace", source=digest, factory=a)["content"], artifact["content"])
        with self.assertRaises(server.ApiError):
            assets("GET", "workspace", source=digest, factory=b)
        self.assertEqual([item["id"] for item in assets("GET", "workspace", factory=b)["assets"]], [foreign])
        alternate = scoped("POST", "processes", a, dict(name="보존할 기존 초안"))
        other_draft = scoped("POST", "assets", a, dict(process_id=alternate["id"], equipment_id=tank))
        options = scoped("POST", "connection", a, dict(equipment_id=tank))["choices"]
        self.assertEqual({choice["id"] for choice in options}, {draft["id"], other_draft["id"]})

    def test_existing_assets_and_project_can_be_assigned_without_recreating_drafts(self):
        directory = "/api/assets/factories"
        endpoint = "/api/assets/workspace"
        workspace = server.api("POST", endpoint, {}, dict(op="create", revision=0, name="PLC 세트", kind="PLC"))
        root = workspace["focus"]
        workspace = server.api("POST", endpoint, {}, dict(op="create", revision=workspace["revision"],
                              name="CPU", kind="CPU", parent=root))
        child = workspace["focus"]
        process_record = self.call("POST", "processes", process())
        draft = self.call("POST", "assets", dict(process_id=process_record["id"], equipment_id=root))
        factory = server.api("POST", directory, {}, dict(op="create-factory", revision=workspace["revision"],
                             company="가상 고객", name="가상 1공장"))["focus"]
        with self.assertRaises(server.ApiError):
            self.call("POST", "assign", dict(revision=process_record["revision"], target_factory=factory), process_record["id"])
        preview = server.api("GET", directory, {"assign": [root]}, None)
        self.assertEqual({item["name"] for item in preview["members"]}, {"PLC 세트", "CPU"})
        server.api("POST", directory, {}, dict(op="assign-factory", revision=preview["revision"],
                   id=root, target_factory=factory))
        self.assertFalse(server.api("GET", endpoint, {}, None)["assets"])
        self.call("POST", "assign", dict(revision=process_record["revision"], target_factory=factory), process_record["id"])
        scoped = {"factory": [factory]}
        moved = server.api("GET", endpoint, scoped, None)
        self.assertEqual({item["id"] for item in moved["assets"]}, {root, child})
        self.assertEqual(next(item for item in moved["assets"] if item["id"] == child)["parent"], root)
        result = server.api("GET", "/api/platform/asset", dict(scoped, id=[draft["id"]]), None)
        self.assertEqual(result["project"], draft["project"])

    def test_equipment_link_is_idempotent_and_keeps_processes_independent(self):
        endpoint = "/api/assets/workspace"
        state = server.api("POST", endpoint, {}, dict(op="create", revision=0, name="가상 PLC", kind="PLC",
                                                     fields={"manufacturer": "Demo", "model": "CPU-001"}))
        equipment_id = state["focus"]
        p1, p2 = (self.call("POST", "processes", process(name)) for name in ("공정 A", "공정 B"))
        first = self.call("POST", "assets", dict(process_id=p1["id"], equipment_id=equipment_id))
        again = self.call("POST", "assets", dict(process_id=p1["id"], equipment_id=equipment_id))
        second = self.call("POST", "assets", dict(process_id=p2["id"], equipment_id=equipment_id))
        self.assertEqual(first["id"], again["id"])
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["project"]["asset"]["asset_id"], equipment_id)
        self.assertEqual(second["project"]["asset"]["aas_id"], first["project"]["asset"]["aas_id"])
        draft = project()
        saved = self.call("PUT", "asset", dict(project=draft, revision=first["revision"]), first["id"])
        self.assertEqual(saved["project"]["asset"]["asset_id"], equipment_id)
        self.assertEqual(saved["project"]["tags"], aas.normalize(draft)["tags"])
        self.assertEqual(self.call("GET", "asset", key=second["id"])["project"]["tags"], [])
        plan = self.call("POST", "plan", dict(revision=saved["revision"]), first["id"])
        server.api("POST", endpoint, {}, dict(op="edit", revision=state["revision"], id=equipment_id,
                                              name="교체 후 가상 PLC", kind="PLC"))
        with self.assertRaises(server.ApiError):
            self.call("POST", "apply", dict(revision=saved["revision"], config_revision=plan["config_revision"]), first["id"])
        self.assertFalse(self.state.raw["devices"])

    def test_same_template_two_processes_have_independent_bindings(self):
        self.shared = project()
        a, b = self.new_asset("공정 A"), self.new_asset("공정 B")
        pa = self.call("POST", "plan", {"revision": a["revision"]}, a["id"])
        self.call("POST", "apply", {"revision": a["revision"], "config_revision": pa["config_revision"]}, a["id"])
        pb = self.call("POST", "plan", {"revision": b["revision"]}, b["id"])
        self.assertFalse(pb["conflicts"])
        self.assertNotEqual(pa["additions"]["devices"], pb["additions"]["devices"])
        self.call("POST", "apply", {"revision": b["revision"], "config_revision": pb["config_revision"]}, b["id"])
        self.assertEqual(len(self.state.raw["devices"]), 2)
        duplicate = self.call("POST", "plan", {"revision": b["revision"]}, b["id"])
        self.assertFalse(duplicate["can_apply"])
        with self.assertRaises(server.ApiError):
            self.call("POST", "apply", {"revision": b["revision"], "config_revision": duplicate["config_revision"]}, b["id"])
        assets = [p["assets"][0] for p in self.call("GET", "processes")["processes"]]
        self.assertTrue(all(a["configured"] and a["config_matches"] for a in assets))
        altered = copy.deepcopy(a["project"])
        altered["tags"][0]["factor"] = 2
        self.call("PUT", "asset", {"project": altered, "revision": a["revision"]}, a["id"])
        summary = self.call("GET", "processes")["processes"][0]["assets"][0]
        self.assertTrue(summary["configured"])
        self.assertFalse(summary["config_matches"])

    def test_preview_rejects_changed_draft_config_duplicate_and_running(self):
        self.shared = project()
        a = self.new_asset("공정 A")
        plan = self.call("POST", "plan", {"revision": a["revision"]}, a["id"])
        fresh = self.call("PUT", "asset", {"project": self.shared, "revision": a["revision"]}, a["id"])
        with self.assertRaises(server.ApiError):
            self.call("POST", "apply", {"revision": a["revision"], "config_revision": plan["config_revision"]}, a["id"])
        class Running:
            running = True
        self.state.runner = Running()
        with self.assertRaises(server.ApiError):
            self.call("POST", "apply", {"revision": fresh["revision"], "config_revision": plan["config_revision"]}, a["id"])
        self.state.runner = None
        self.state.raw["devices"]["existing"] = {"host": "127.0.0.1"}
        with self.assertRaises(server.ApiError):
            self.call("POST", "apply", {"revision": fresh["revision"], "config_revision": plan["config_revision"]}, a["id"])
        self.assertEqual(list(self.state.raw["devices"]), ["existing"])

    def test_source_http_download_and_missing_id(self):
        p = self.call("POST", "processes", process())
        a = self.call("POST", "assets", {"process_id": p["id"], "name": "PLC"})
        data = aas.package(project())
        self.call("POST", "import", {"filename": "original.aasx", "content": base64.b64encode(data).decode(), "revision": a["revision"]}, a["id"])
        with patch.object(server, "PASSWORD", None, create=True):
            httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            worker = threading.Thread(target=httpd.serve_forever, daemon=True)
            worker.start()
            try:
                connection = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
                connection.request("GET", "/api/platform/source?id=" + a["id"])
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertIn("attachment", response.getheader("Content-Disposition"))
                self.assertEqual(response.read(), data)
                connection.request("GET", "/api/platform/source?id=../project.json")
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
                connection.close()
            finally:
                httpd.shutdown()
                httpd.server_close()
                worker.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
