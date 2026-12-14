"""Local order/process portfolio. Caller serializes access with State.lock.

Project records are organizational boundaries, not tenant authorization. Device
I/O remains exclusively in the existing collector; storing a file never runs it.
"""
import base64
import copy
import hashlib
import json
import os
import re
import uuid

import aas_service as aas

STAGES = {"inquiry": "상담 접수", "survey": "현장 조사", "design": "연결 설계",
          "commissioning": "현장 검증", "operation": "운영", "hold": "보류"}


def text(raw, key, required=False, limit=500):
    value = raw.get(key, "")
    if not isinstance(value, str) or len(value) > limit or aas.invalid_unicode(value) or any(ord(c) < 32 and (c != "\n" or key != "objective") for c in value):
        raise aas.AasError(f"{key}: {limit}자 이내의 텍스트를 입력하세요.")
    value = value.strip()
    if required and not value:
        raise aas.AasError(f"{key}: 필수 항목을 입력하세요.")
    return value


def new_id():
    return str(uuid.uuid4())


class Portfolio:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.root = os.path.join(data_dir, "aas")
        self.path = os.path.join(self.root, "portfolio.json")

    def write(self, doc):
        os.makedirs(self.root, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(tmp, self.path)

    def load(self):
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        doc = {"version": 1, "processes": {}, "assets": {}}
        # Import an existing draft once, keeping the original file untouched.
        legacy = aas.ProjectStore(self.data_dir).load()
        if legacy["revision"] is not None:
            pid, aid = new_id(), new_id()
            now = aas.stamp()
            doc["processes"][pid] = {"id": pid, "customer": "기존 작업", "factory": "미분류 공장",
                "name": "기존 설비 프로젝트", "owner": "", "due_date": "", "objective": "기존 초안에서 이전됨",
                "stage": "design", "revision": new_id(), "updated_at": now}
            doc["assets"][aid] = dict(legacy, id=aid, process_id=pid, source=None,
                                      binding_scope=legacy["project"]["asset"]["asset_id"])
        self.write(doc)
        return doc

    def find(self, doc, section, key):
        if not isinstance(key, str) or key not in doc[section]:
            raise aas.AasError("프로젝트 또는 설비를 찾을 수 없습니다. 목록에서 다시 선택하세요.")
        return doc[section][key]

    def check_revision(self, record, revision):
        if record["revision"] != revision:
            raise aas.AasError("다른 창에서 변경했습니다. 새로고침 후 다시 시도하세요.")

    def process_fields(self, raw):
        if not isinstance(raw, dict):
            raise aas.AasError("프로젝트 정보는 객체 형식이어야 합니다.")
        result = {k: text(raw, k, k in ("customer", "factory", "name"), 2000 if k == "objective" else 200)
                  for k in ("customer", "factory", "name", "owner", "due_date", "objective")}
        due = result["due_date"]
        if due:
            from datetime import date
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due):
                    raise ValueError()
                date.fromisoformat(due)
            except ValueError:
                raise aas.AasError("목표일을 올바른 날짜로 입력하세요.")
        result["stage"] = raw.get("stage", "inquiry")
        if not isinstance(result["stage"], str) or result["stage"] not in STAGES:
            raise aas.AasError("진행 단계를 확인하세요.")
        return result

    def create_process(self, raw, factory_id='', doc=None):
        fields = self.process_fields(raw)
        persist = doc is None
        if persist:
            doc = self.load()
        if len(doc["processes"]) >= 200:
            raise aas.AasError("현재 로컬 저장소는 프로젝트 200개까지 지원합니다.")
        pid = new_id()
        record = dict(fields, id=pid, revision=new_id(), updated_at=aas.stamp())
        if factory_id:
            record["factory_id"] = factory_id
        doc["processes"][pid] = record
        if persist:
            self.write(doc)
        return record

    def update_process(self, pid, raw, revision):
        doc = self.load()
        record = self.find(doc, "processes", pid)
        self.check_revision(record, revision)
        record.update(self.process_fields(raw), revision=new_id(), updated_at=aas.stamp())
        self.write(doc)
        return record

    def process(self, pid):
        return self.find(self.load(), "processes", pid)

    def assign_process(self, pid, revision, factory, workspace):
        doc = self.load()
        record = self.find(doc, "processes", pid)
        self.check_revision(record, revision)
        if record.get("factory_id"):
            raise aas.AasError("이미 공장에 배정된 프로젝트입니다.")
        scoped_ids = {item["id"] for item in workspace["assets"]}
        referenced = {draft[key] for draft in doc["assets"].values() if draft["process_id"] == pid
                      for key in ("equipment_id", "source_equipment_id") if draft.get(key)}
        if not referenced <= scoped_ids:
            raise aas.AasError("프로젝트에 연결된 설비를 먼저 같은 공장에 지정하세요.")
        record.update(factory_id=factory["id"], customer=factory["company"], factory=factory["name"],
                      revision=new_id(), updated_at=aas.stamp())
        self.write(doc)
        return record

    def factory_connection(self, factory, equipment, imported_project=None):
        doc = self.load()
        processes = {pid: item for pid, item in doc["processes"].items()
                     if item.get("factory_id") == factory["id"]}
        drafts = [row for row in doc["assets"].values()
                  if row["process_id"] in processes and row.get("equipment_id") == equipment["id"]]
        if imported_project and len(drafts) == 1:
            draft = drafts[0]
            project = draft["project"]
            if (not draft.get("source_equipment_id") and not project["tags"]
                    and project["connection"] == aas.initial_project()["connection"]):
                return {"id": self.save_asset(draft["id"], imported_project, draft["revision"],
                                              equipment, equipment["id"])["id"]}
        choices = [{"id": row["id"], "name": processes[row["process_id"]]["name"] + " · " + ", ".join(t.get("label") or t["name"] for t in row["project"]["tags"][:2]),
                    "tags": len(row["project"]["tags"])}
                   for row in drafts]
        if len(choices) == 1:
            return {"id": choices[0]["id"]}
        if choices:
            return {"choices": choices}
        default = next((p for p in processes.values() if p.get("factory_workspace")), None)
        if default is None:
            default = self.create_process({"name": "공장 데이터 연결", "customer": factory["company"],
                                           "factory": factory["name"]}, factory["id"], doc)
            default["factory_workspace"] = True
        return {"id": self.create_asset(default["id"], equipment["name"], equipment, doc,
                                        imported_project)["id"]}

    def create_asset(self, pid, name, equipment=None, doc=None, imported_project=None):
        if doc is None:
            doc = self.load()
        self.find(doc, "processes", pid)
        if equipment:
            for draft in doc["assets"].values():
                if draft["process_id"] == pid and draft.get("equipment_id") == equipment["id"]:
                    return self.public_asset(draft)
        if len(doc["assets"]) >= 1000:
            raise aas.AasError("현재 로컬 저장소는 설비 1000개까지 지원합니다.")
        name = text({"name": name}, "name", True, 500 if equipment else 200)
        project = copy.deepcopy(imported_project) if imported_project else aas.initial_project()
        project["asset"]["name"] = name
        aid = new_id()
        record = {"id": aid, "process_id": pid, "project": project, "revision": new_id(),
                  "updated_at": aas.stamp(), "source": None}
        if equipment:
            record["equipment_id"] = equipment["id"]
            if imported_project:
                record["source_equipment_id"] = equipment["id"]
            self.use_equipment_identity(record, equipment)
            record["project"] = aas.normalize(record["project"])
        doc["assets"][aid] = record
        self.write(doc)
        return self.public_asset(record)

    @staticmethod
    def use_equipment_identity(record, equipment):
        identity = record["project"]["asset"]
        identity.update(name=equipment["name"], asset_id=equipment["id"], aas_id=equipment["shell"])
        for key in ("manufacturer", "model", "serial", "location"):
            identity[key] = " ".join(equipment["fields"].get(key, "").split())[:500]

    def public_asset(self, record):
        return copy.deepcopy(record)

    def asset(self, aid):
        doc = self.load()
        record = self.public_asset(self.find(doc, "assets", aid))
        record["process"] = copy.deepcopy(self.find(doc, "processes", record["process_id"]))
        return record

    def save_asset(self, aid, project, revision, equipment=None, source_id=None):
        doc = self.load()
        record = self.find(doc, "assets", aid)
        self.check_revision(record, revision)
        record.update(project=aas.normalize(project), revision=new_id(), updated_at=aas.stamp())
        if equipment:
            self.use_equipment_identity(record, equipment)
            record["project"] = aas.normalize(record["project"])
        if source_id is not None:
            record["source_equipment_id"] = source_id
        self.write(doc)
        return self.public_asset(record)

    def move_measurement(self, aid, revision, index, source_id):
        doc = self.load()
        row = self.find(doc, "assets", aid)
        self.check_revision(row, revision)
        tags = row["project"]["tags"]
        if type(index) is not int or not 0 <= index < len(tags):
            raise aas.AasError("측정값을 다시 선택하세요.")
        if row.get("source_equipment_id") == source_id:
            return {"id": aid}
        row.update(revision=new_id(), updated_at=aas.stamp())
        if len(tags) > 1:
            if len(doc["assets"]) >= 1000:
                raise aas.AasError("초안 저장 한도를 초과했습니다.")
            moved = tags.pop(index)
            row = copy.deepcopy(row)
            row.pop("binding_scope", None)
            row.update(id=new_id(), revision=new_id())
            doc["assets"][row["id"]] = row
            row["project"]["tags"] = [moved]
        row["source_equipment_id"] = source_id
        row["project"]["connection"] = aas.initial_project()["connection"]
        row["project"]["tags"][0].update(address="", type="", factor=1, offset=0,
                                           area="holding", word_order="big")
        self.write(doc)
        return {"id": row["id"]}

    def import_asset(self, aid, raw):
        doc = self.load()
        record = self.find(doc, "assets", aid)
        self.check_revision(record, raw.get("revision"))
        filename = text(raw, "filename", True, 200)
        result = aas.inspect_upload(filename, raw.get("content"))
        project = result["project"]
        if project is None:
            shell = next((s for s in result["shells"] if s["id"] == raw.get("shell_id")), None)
            if shell is None:
                raise aas.AasError("가져올 AAS 설비를 선택하세요.")
            project = aas.initial_project()
            project["asset"].update(name=shell["name"], aas_id=shell["id"])
            if shell["asset_id"]:
                project["asset"]["asset_id"] = shell["asset_id"]
            if result.get('preserved'):
                project['extensions'] = {'external': result['preserved']}
        project = aas.normalize(project)
        data = base64.b64decode(raw["content"], validate=True)
        digest = hashlib.sha256(data).hexdigest()
        folder = os.path.join(self.root, "sources")
        os.makedirs(folder, exist_ok=True)
        # Content-addressed immutable source; no ZIP extraction or input paths.
        path = os.path.join(folder, digest)
        if not os.path.exists(path):
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        record.update(project=project, source={"filename": result["filename"], "sha256": digest,
            "uploaded_at": aas.stamp(), "size": len(data)}, revision=new_id(), updated_at=aas.stamp())
        self.write(doc)
        return self.public_asset(record)

    def source(self, aid):
        record = self.asset(aid)
        source = record["source"]
        if not source:
            raise aas.AasError("보관된 원본 파일이 없습니다.")
        digest = source["sha256"]
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise aas.AasError("원본 파일 정보가 올바르지 않습니다.")
        with open(os.path.join(self.root, "sources", digest), "rb") as f:
            data = f.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise aas.AasError("원본 파일 무결성을 확인할 수 없습니다.")
        return source["filename"], data

    def summary(self, existing, factory_id='', workspace=None):
        doc = self.load()
        processes = []
        equipment = {item["id"]: item for item in workspace["assets"]} if workspace is not None else None
        for process in doc["processes"].values():
            if process.get("factory_id", "") != factory_id:
                continue
            assets = []
            for asset in doc["assets"].values():
                if asset["process_id"] != process["id"]:
                    continue
                item = equipment.get(asset.get("equipment_id")) if equipment is not None else None
                if factory_id and equipment is not None and asset.get("equipment_id") and item is None:
                    continue
                report = aas.assess(asset["project"])
                binding = "aas_" + hashlib.sha256(asset["id"].encode()).hexdigest()[:12]
                # Migration also recognizes the old single-draft binding.
                scope = asset.get("binding_scope", asset["id"])
                if asset.get("binding_scope"):
                    binding = "aas_" + hashlib.sha256(scope.encode()).hexdigest()[:12]
                device = binding if binding in existing.get("devices", {}) else None
                job = device + "_monitor" if device else None
                configured = bool(device and job in existing.get("jobs", {}))
                matches = False
                available = not factory_id or (equipment is not None and
                    asset.get("source_equipment_id") in equipment and (not asset.get("equipment_id") or item))
                if configured and report["can_apply"] and available:
                    plan = aas.config_plan(asset["project"], existing, scope=scope)
                    matches = all(existing.get(section, {}).get(name) == value
                                  for section, values in plan["additions"].items() for name, value in values.items())
                assets.append({"id": asset["id"], "name": (item["name"] if item else asset["project"]["asset"]["name"]) or "이름 없는 설비",
                    "equipment_id": asset.get("equipment_id"), "source_equipment_id": asset.get("source_equipment_id"),
                    "revision": asset["revision"], "measurements": [{"name": tag["name"], "label": tag.get("label") or tag["name"],
                                      "address_ready": bool(tag["address"] and tag["type"])}
                                     for tag in asset["project"]["tags"]],
                    "updated_at": asset["updated_at"], "source": asset["source"], "tags": len(asset["project"]["tags"]),
                    "can_export": report["can_export"], "can_apply": report["can_apply"] and (
                        not factory_id or (equipment is not None and asset.get("source_equipment_id") in equipment)),
                    "configured": configured, "config_matches": matches, "job": job if configured else None,
                    "issues": len([i for i in report["issues"] if i["level"] != "warning"]),
                    "recommendations": report["recommendations"]})
            processes.append(dict(process, assets=assets))
        return {"processes": processes, "stages": STAGES}
