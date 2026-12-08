"""Native document/workspace integration without a solver, server, or native dialogs."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
import uuid
from unittest import mock

from fairbeam import documents as doc, modelfiles
from fairbeam import document_workspace
from fairbeam.design import blank_design
from fairbeam.document_workspace import DocumentWorkspace


class DocumentWorkspaceTests(unittest.TestCase):
    def test_first_save_draft_snapshot_never_updates_source_json(self):
        file = self.workspace_design()
        source = modelfiles.design_path(self.models, file['id'])
        before = source.read_bytes()
        self.bridge.record_completed(self.completed(file))
        draft = copy.deepcopy(file['design'])
        draft['model']['name'] = 'Unsaved changes'
        saved = self.bridge.save(self.path, file['id'], file['hash'], design=draft)
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(saved['file']['design'], draft)
        self.assertEqual(doc.read(self.path)[0]['design'], draft)
        self.assertNotEqual(saved['file']['id'], file['id'])
        self.assertEqual([r['status'] for r in saved['results']], ['stale'])

    def test_first_save_draft_validation_concurrency_and_bound_guards(self):
        file = self.workspace_design()
        before = modelfiles.design_path(self.models, file['id']).read_bytes()
        for design in ({}, {'schema': 'unknown'}):
            with self.assertRaises(doc.DocumentError):
                self.bridge.save(self.path, file['id'], file['hash'], design=design)
        wrong_identity = copy.deepcopy(file['design'])
        wrong_identity['model']['id'] = 'different-model'
        with self.assertRaisesRegex(doc.DocumentError, 'source model identity'):
            self.bridge.save(self.path, file['id'], file['hash'], design=wrong_identity)
        with self.assertRaises(doc.DocumentConflict):
            self.bridge.save(self.path, file['id'], '0' * 64, design=file['design'])
        self.assertFalse(self.path.exists())
        self.assertEqual(len(list(self.models.glob('*.design.json'))), 1)
        self.assertEqual(modelfiles.design_path(self.models, file['id']).read_bytes(), before)
        saved = self.bridge.save(self.path, file['id'], file['hash'], design=file['design'])
        for identity in (saved['document']['id'], None):
            with self.subTest(identity=identity), self.assertRaises(doc.DocumentError):
                self.bridge.save(self.root / 'another.fb', saved['file']['id'], saved['file']['hash'],
                                 document_id=identity, save_as=True, design=file['design'])

    def test_failed_first_snapshot_save_leaves_original_json_and_no_clone(self):
        file = self.workspace_design()
        before = modelfiles.design_path(self.models, file['id']).read_bytes()
        draft = copy.deepcopy(file['design'])
        draft['model']['name'] = 'Draft only'
        with mock.patch.object(doc, 'save', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.bridge.save(self.path, file['id'], file['hash'], design=draft)
        self.assertEqual(modelfiles.design_path(self.models, file['id']).read_bytes(), before)
        self.assertEqual(len(list(self.models.glob('*.design.json'))), 1)
        self.assertEqual(list(self.bridge.state_dir.glob('*.json')), [])

    def test_optional_section_export_failure_keeps_document_saved(self):
        self.sidecar()
        self.write_document()
        opened = self.bridge.open(self.path)
        with mock.patch('fairbeam.document_exports.export_sections', side_effect=OSError('disk full')):
            result = self.bridge.save(self.path, opened['file']['id'], opened['file']['hash'],
                                      opened['document']['revision'], self.document['id'])
        self.assertTrue(any('Organized result export' in w for w in result['warnings']))
        self.assertEqual(len(result['warnings']), len(result['warning_details']))
        self.assertIn({'code': 'warning.export_unavailable', 'args': {'detail': 'disk full'}}, result['warning_details'])
        encoded = json.loads(json.dumps(result))
        self.assertTrue(all(isinstance(w, str) for w in encoded['warnings']), 'older native shells still receive strings')
        self.assertEqual(len(doc.read(self.path)[0]['results']), 1)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.models = self.root / "models"
        self.projects = self.root / "projects"
        self.history = self.root / "history"
        self.models.mkdir()
        self.projects.mkdir()
        self.path = self.root / "İzmir patch.fb"
        self.design = blank_design("original-model", "İzmir patch")
        self.document = doc.create(self.design, "İzmir patch.results")
        self.manager = SimpleNamespace(input_path=lambda job: job.snapshot_path)
        self.bridge = DocumentWorkspace(self.models, self.projects, self.history, self.manager)

    def write_document(self):
        return doc.save(self.path, self.document)

    def sidecar(self, design=None, file="run.json", raw=None):
        design = self.design if design is None else design
        raw = raw or json.dumps({"schema": "fairbeam.project/1", "model": design["model"],
                                 "results": {"bands": []}}, ensure_ascii=False).encode("utf-8")
        folder = self.root / self.document["results_directory"]
        folder.mkdir(exist_ok=True)
        (folder / file).write_bytes(raw)
        reference = {"file": file, "sha256": doc.digest(raw), "design_sha256": doc.design_digest(design)}
        self.document["results"].append(reference)
        return reference, raw

    def workspace_design(self):
        modelfiles.create_design(self.models, "my_patch", self.design)
        return modelfiles.read_design_file(self.models, "my_patch")

    def saved_edit(self, file, name="Edited patch"):
        design = copy.deepcopy(file["design"])
        design["model"]["name"] = name
        modelfiles.save_design(self.models, self.history, file["id"], design, file["hash"])
        return modelfiles.read_design_file(self.models, file["id"])

    def completed(self, file, name="result.json", job_id="job-one"):
        source = self.root / (job_id + ".design.json")
        raw = json.dumps(file["design"], ensure_ascii=False).encode("utf-8")
        source.write_bytes(raw)
        result = {"schema": "fairbeam.project/1", "model": file["design"]["model"], "results": {"bands": []}}
        (self.projects / name).write_text(json.dumps(result), encoding="utf-8")
        return SimpleNamespace(status="done", bundle=name, input_snapshot={"sha256": doc.digest(raw)},
                               kind="run", model=file["id"], id=job_id, snapshot_path=str(source))

    def save_opened(self, opened, file=None):
        file = file or opened["file"]
        return self.bridge.save(self.path, file["id"], file["hash"],
                                base_hash=opened["document"]["revision"], document_id=opened["document"]["id"])

    def test_identity_lookup_does_not_create_metadata_for_legacy_design(self):
        file = self.workspace_design()
        with mock.patch.object(Path, "mkdir", side_effect=AssertionError("read must not create directories")):
            self.assertIsNone(self.bridge.document_id_for(file["id"]))
        self.assertFalse(self.bridge.state_dir.exists())

    def test_identity_lookup_rejects_ambiguous_workspace_binding(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        duplicate = self.bridge._state(saved["document"]["id"])
        duplicate["id"] = doc.create(file["design"], "another.results")["id"]
        self.bridge._write_state(duplicate)
        with self.assertRaisesRegex(doc.DocumentConflict, "Multiple documents"):
            self.bridge.document_id_for(saved["file"]["id"])

    def test_identity_lookup_ignores_foreign_and_malformed_metadata(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        state_path = self.bridge._state_path(saved["document"]["id"])
        foreign = {
            "notes.json": b"[1,2]",
            "._" + state_path.name: b"\x00\x05\x16\x07\xff\xfe",
            state_path.stem + " copy.json": state_path.read_bytes(),
            str(uuid.uuid4()) + ".json": b"\xff\xfe",
            str(uuid.uuid4()) + ".json": b"{",
            str(uuid.uuid4()) + ".json": b"[]",
            str(uuid.uuid4()) + ".json": b'{"schema":"some.other/1"}',
        }
        for name, raw in foreign.items():
            (self.bridge.state_dir / name).write_bytes(raw)
        with self.assertLogs("fairbeam.document_workspace", level="WARNING"):
            self.assertEqual(self.bridge.document_id_for(saved["file"]["id"]), saved["document"]["id"])
        # First-save discovery for an unrelated JSON design must also remain usable.
        another = self.root / "another.fb"
        with self.assertLogs("fairbeam.document_workspace", level="WARNING"):
            copied = self.bridge.save(another, file["id"], file["hash"])
        self.assertTrue(another.is_file())
        self.assertNotEqual(copied["document"]["id"], saved["document"]["id"])
        for name, raw in foreign.items():
            self.assertEqual((self.bridge.state_dir / name).read_bytes(), raw)

    def test_identity_lookup_keeps_mismatched_binding_fail_closed(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        state = self.bridge._state(saved["document"]["id"])
        state["id"] = str(uuid.uuid4())
        self.bridge._state_path(saved["document"]["id"]).write_text(json.dumps(state), encoding="utf-8")
        with self.assertRaisesRegex(doc.DocumentError, "identity"):
            self.bridge.document_id_for(saved["file"]["id"])

    def test_identity_lookup_skips_an_unreadable_unrelated_state(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        unrelated = self.bridge.state_dir / (str(uuid.uuid4()) + ".json")
        unrelated.write_bytes(b"{}")
        read = document_workspace._json_file
        def unreadable(path):
            if path == unrelated:
                raise PermissionError("access denied")
            return read(path)
        with mock.patch.object(document_workspace, "_json_file", side_effect=unreadable):
            with self.assertLogs("fairbeam.document_workspace", level="WARNING") as messages:
                self.assertEqual(self.bridge.document_id_for(saved["file"]["id"]), saved["document"]["id"])
        self.assertTrue(any(unrelated.name in line for line in messages.output))

    def test_identity_lookup_skips_unrelated_state_with_unavailable_lstat(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        unrelated = self.bridge.state_dir / (str(uuid.uuid4()) + ".json")
        unrelated.write_bytes(b"{}")
        lstat = Path.lstat
        for error in (FileNotFoundError("state disappeared after listing"), PermissionError("access denied")):
            with self.subTest(error=type(error).__name__):
                def unavailable(path, *args, **kwargs):
                    if path == unrelated:
                        raise error
                    return lstat(path, *args, **kwargs)
                with mock.patch.object(Path, "lstat", autospec=True, side_effect=unavailable):
                    with self.assertLogs("fairbeam.document_workspace", level="WARNING") as messages:
                        self.assertEqual(self.bridge.document_id_for(saved["file"]["id"]), saved["document"]["id"])
                self.assertTrue(any(unrelated.name in line for line in messages.output))
        self.assertEqual(unrelated.read_bytes(), b"{}")

    def test_unbound_save_after_restart_copies_key_without_reading_original_document(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        file = saved["file"]
        original = self.path.read_bytes()
        edited = self.saved_edit(file)
        self.bridge.record_completed(self.completed(edited))
        restarted = DocumentWorkspace(self.models, self.projects, self.history, self.manager)
        with mock.patch.object(doc, "read", side_effect=AssertionError("unbound save must not read the original")):
            copied = restarted.save(self.root / "unbound-copy.fb", edited["id"], edited["hash"], save_as=True)
        self.assertNotEqual(copied["file"]["id"], file["id"])
        self.assertTrue(copied["file"]["id"].startswith("fb_"))
        self.assertNotEqual(copied["file"]["document_id"], saved["file"]["document_id"])
        self.assertEqual(restarted.document_id_for(file["id"]), saved["document"]["id"])
        self.assertEqual(restarted.document_id_for(copied["file"]["id"]), copied["document"]["id"])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(copied["file"]["design"], edited["design"])
        self.assertEqual([result["status"] for result in copied["results"]], ["current"])
        self.assertTrue(any("explicitly opening the original" in warning for warning in copied["warnings"]))

    def test_identity_lookup_rejects_linked_state_directory_and_file(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        state = self.bridge._state_path(saved["document"]["id"])
        outside = self.root / "outside-state.json"
        state.rename(outside)
        try:
            state.symlink_to(outside)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(doc.DocumentError):
            self.bridge.document_id_for(file["id"])
        state.unlink()
        outside.rename(state)
        folder = self.root / "outside-state"
        self.bridge.state_dir.rename(folder)
        self.bridge.state_dir.symlink_to(folder, target_is_directory=True)
        with self.assertRaisesRegex(doc.DocumentError, "link"):
            self.bridge.document_id_for(file["id"])
        self.assertEqual(list(folder.iterdir()), [folder / state.name])

    def test_open_reopen_restart_preserves_key_embedded_identity_and_bytes(self):
        reference, raw = self.sidecar()
        self.write_document()
        first = self.bridge.open(self.path)
        restarted = DocumentWorkspace(self.models, self.projects, self.history, self.manager)
        again = restarted.open(self.path)
        self.assertEqual(first["file"]["id"], again["file"]["id"])
        self.assertEqual(first["file"]["design"], self.design)
        self.assertEqual(len(list(self.models.glob("*.design.json"))), 1)
        self.assertEqual(len(list(self.projects.glob("*.json"))), 1)
        self.assertEqual((self.projects / first["results"][0]["project_file"]).read_bytes(), raw)
        self.assertEqual(first["results"][0]["status"], "current")
        self.assertEqual(first["results"][0]["design_sha256"], reference["design_sha256"])

    def test_move_and_copy_same_document_uuid_reuse_workspace_key(self):
        self.write_document()
        first = self.bridge.open(self.path)
        moved = self.root / "moved.fb"
        self.path.rename(moved)
        self.assertEqual(self.bridge.open(moved)["file"]["id"], first["file"]["id"])
        self.assertEqual(len(list(self.models.glob("*.design.json"))), 1)

    def test_missing_and_corrupt_sidecars_recover_editable_design(self):
        self.sidecar(file="missing.json")
        self.sidecar(file="corrupt.json")
        folder = self.root / self.document["results_directory"]
        (folder / "missing.json").unlink()
        (folder / "corrupt.json").write_text("broken", encoding="utf-8")
        self.write_document()
        opened = self.bridge.open(self.path)
        self.assertEqual(opened["file"]["design"], self.design)
        self.assertEqual([r["status"] for r in opened["results"]], ["missing", "invalid"])
        edited = self.saved_edit(opened["file"])
        saved = self.save_opened(opened, edited)
        self.assertEqual(len(saved["results"]), 2)
        self.assertEqual(doc.read(self.path)[0]["results"], self.document["results"])

    def test_wrong_model_sidecar_is_not_imported(self):
        other = blank_design("someone-else", "Other")
        self.sidecar(design=other)
        self.write_document()
        opened = self.bridge.open(self.path)
        self.assertEqual(opened["results"][0]["status"], "invalid")
        self.assertEqual(list(self.projects.glob("*.json")), [])

    def test_old_results_stay_stale_after_edit_save_and_reopen(self):
        reference, _ = self.sidecar()
        self.write_document()
        opened = self.bridge.open(self.path)
        edited = self.saved_edit(opened["file"])
        saved = self.save_opened(opened, edited)
        self.assertEqual(saved["results"][0]["status"], "stale")
        self.assertEqual(saved["results"][0]["design_sha256"], reference["design_sha256"])
        reopened = self.bridge.open(self.path)
        self.assertEqual(reopened["results"][0]["status"], "stale")
        self.assertEqual(reopened["file"]["design"], edited["design"])

    def test_first_native_save_forks_json_and_later_edits_preserve_original(self):
        file = self.workspace_design()
        source = self.models / (file['id'] + modelfiles.DESIGN_SUFFIX)
        original = source.read_bytes()
        self.bridge.record_completed(self.completed(file))
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        reopened = self.bridge.open(self.path)
        self.assertNotEqual(saved["file"]["id"], file["id"])
        self.assertTrue(saved["file"]["id"].startswith('fb_'))
        self.assertEqual(reopened["file"]["id"], saved["file"]["id"])
        self.assertEqual(saved["file"]["design"], file["design"])
        self.assertEqual(len(list(self.models.glob("*.design.json"))), 2)
        self.assertIsNone(self.bridge.document_id_for(file['id']))
        self.assertEqual([r['status'] for r in saved['results']], ['current'])
        # Later runs of the original JSON are not owned by the new portable document.
        self.bridge.record_completed(self.completed(file, name='json-only.json', job_id='json-only-job'))
        edited = self.saved_edit(reopened['file'])
        again = self.save_opened(reopened, edited)
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(doc.read(self.path)[0]['design'], edited['design'])
        self.assertEqual([r['status'] for r in again['results']], ['stale'])
        self.assertEqual(self.bridge.open(self.path)['file']['id'], saved['file']['id'])

    def test_long_unicode_filename_gets_a_portable_adjacent_results_name(self):
        file = self.workspace_design()
        path = self.root / (("ü" * 88) + ".fb")
        saved = self.bridge.save(path, file["id"], file["hash"])
        self.assertLessEqual(len(saved["document"]["results_directory"].encode("utf-8")), 180)
        self.assertEqual(doc.read(path)[0]["design"], file["design"])

    def test_first_native_save_of_readonly_example_creates_editable_workspace_copy(self):
        design = blank_design("yagi-867", "Bundled example")
        source = self.models / "yagi_867.design.json"
        source.write_text(modelfiles._design_text(design), encoding="utf-8")
        file = modelfiles.read_design_file(self.models, "yagi_867")
        self.assertTrue(file["readonly"])
        saved = self.bridge.save(self.path, file["id"], file["hash"], save_as=True)
        self.assertNotEqual(saved["file"]["id"], file["id"])
        self.assertFalse(saved["file"]["readonly"])
        self.assertEqual(saved["file"]["design"], design)
        self.assertEqual(modelfiles.read_design_file(self.models, "yagi_867")["hash"], file["hash"])
        self.assertFalse(self.bridge.open(self.path)["file"]["readonly"])

    def test_save_as_makes_independent_uuid_workspace_and_copies_original_result(self):
        reference, raw = self.sidecar()
        self.write_document()
        opened = self.bridge.open(self.path)
        edited = self.saved_edit(opened["file"])
        other = self.root / "Separate copy.fb"
        copied = self.bridge.save(other, edited["id"], edited["hash"],
                                  document_id=opened["document"]["id"], save_as=True)
        self.assertNotEqual(copied["document"]["id"], opened["document"]["id"])
        self.assertNotEqual(copied["file"]["id"], opened["file"]["id"])
        self.assertEqual(copied["file"]["design"], edited["design"])
        self.assertEqual(copied["results"][0]["status"], "stale")
        self.assertEqual(copied["results"][0]["design_sha256"], reference["design_sha256"])
        self.assertEqual((other.parent / copied["document"]["results_directory"] / reference["file"]).read_bytes(), raw)
        self.assertEqual(doc.read(self.path)[0]["design"], self.design)
        self.assertEqual(self.bridge.open(other)["file"]["id"], copied["file"]["id"])
        self.assertEqual(self.bridge.open(self.path)["file"]["design"], self.design)
        self.assertEqual(modelfiles.read_design_file(self.models, copied["file"]["id"])["design"], edited["design"])

    def test_interrupted_open_reuses_reserved_binding(self):
        self.write_document()
        create = self.bridge._create_design

        def interrupt_after_create(key, design):
            create(key, design)
            raise OSError("interrupted after workspace creation")

        with mock.patch.object(self.bridge, "_create_design", side_effect=interrupt_after_create):
            with self.assertRaises(OSError):
                self.bridge.open(self.path)
        reopened = self.bridge.open(self.path)
        self.assertEqual(reopened["file"]["design"], self.design)
        self.assertEqual(len(list(self.models.glob("*.design.json"))), 1)

    def test_saves_refuse_old_workspace_hash_and_destination_overwrite(self):
        file = self.workspace_design()
        edited = self.saved_edit(file)
        with self.assertRaises(doc.DocumentConflict):
            self.bridge.save(self.path, file["id"], file["hash"])
        self.assertFalse(self.path.exists())
        self.write_document()
        original = self.path.read_bytes()
        with self.assertRaises(doc.DocumentConflict):
            self.bridge.save(self.path, edited["id"], edited["hash"])
        self.assertEqual(self.path.read_bytes(), original)

    def test_open_project_saves_with_old_timestamp_and_preserves_identity(self):
        self.write_document()
        opened = self.bridge.open(self.path)
        os.utime(self.path, (946684800, 946684800))
        edited = self.saved_edit(opened["file"])
        result = self.save_opened(opened, edited)
        document, revision = doc.read(self.path)
        self.assertEqual(document["id"], opened["document"]["id"])
        self.assertEqual(document["design"], edited["design"])
        self.assertEqual(result["document"]["revision"], revision)

    def test_external_document_change_is_not_overwritten(self):
        revision = self.write_document()
        opened = self.bridge.open(self.path)
        changed = copy.deepcopy(self.document)
        changed["design"]["model"]["name"] = "External change"
        doc.save(self.path, changed, revision)
        edited = self.saved_edit(opened["file"])
        with self.assertRaises(doc.DocumentConflict):
            self.save_opened(opened, edited)
        self.assertEqual(doc.read(self.path)[0], changed)
        self.assertEqual(modelfiles.read_design_file(self.models, edited["id"])["design"], edited["design"])

    def test_failed_document_publication_does_not_erase_newer_workspace_edits_on_reopen(self):
        self.write_document()
        opened = self.bridge.open(self.path)
        edited = self.saved_edit(opened["file"])
        with mock.patch.object(doc, "save", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.save_opened(opened, edited)
        with self.assertRaises(doc.DocumentConflict):
            self.bridge.open(self.path)
        self.assertEqual(modelfiles.read_design_file(self.models, edited["id"])["design"], edited["design"])

    def test_open_refuses_collision_with_an_unrelated_workspace_design(self):
        self.write_document()
        key = "fb_" + self.document["id"].replace("-", "")
        modelfiles.create_design(self.models, key, blank_design("other", "Other"))
        with self.assertRaises(doc.DocumentConflict):
            self.bridge.open(self.path)
        self.assertEqual(modelfiles.read_design_file(self.models, key)["design"]["model"]["name"], "Other")

    def test_completed_run_uses_its_admitted_design_not_current_workspace_design(self):
        file = self.workspace_design()
        job = self.completed(file)
        self.assertTrue(self.bridge.record_completed(job))
        edited = self.saved_edit(file)
        saved = self.bridge.save(self.path, edited["id"], edited["hash"])
        self.assertEqual(len(saved["results"]), 1)
        self.assertEqual(saved["results"][0]["status"], "stale")
        self.assertEqual(saved["results"][0]["design_sha256"], doc.design_digest(file["design"]))
        self.assertEqual(saved["results"][0]["provenance"], "source-design")

    def test_completion_is_recorded_while_save_holds_workspace_lock(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file['id'], file['hash'])
        first = self.completed(saved['file'], job_id='first')
        self.bridge.record_completed(first)
        saved = self.save_opened(saved)
        second = self.completed(saved['file'], name='second.json', job_id='second')
        # Different canonical bytes distinguish the new output from the attached one.
        with (self.projects / second.bundle).open('ab') as stream:
            stream.write(b'\n')
        entered, release = threading.Event(), threading.Event()
        from fairbeam.document_exports import export_sections

        def held_export(*args, **kwargs):
            entered.set()
            if not release.wait(10):
                raise AssertionError('test did not release the save/export barrier')
            return export_sections(*args, **kwargs)

        with ThreadPoolExecutor(max_workers=2) as pool:
            with mock.patch('fairbeam.document_exports.export_sections', side_effect=held_export):
                saving = pool.submit(self.save_opened, saved)
                try:
                    self.assertTrue(entered.wait(5), 'save reached export while holding its real lock')
                    completion = pool.submit(self.bridge.record_completed, second)
                    self.assertTrue(completion.result(timeout=5), 'recording must not wait for save to release its lock')
                finally:
                    release.set()
                saved = saving.result(timeout=5)
        # The in-flight save had already taken its result snapshot. A later save must
        # attach the completed run, including after recreating the workspace bridge.
        self.assertEqual(len(saved['results']), 1)
        self.bridge = DocumentWorkspace(self.models, self.projects, self.history, self.manager)
        again = self.save_opened(saved)
        self.assertEqual(len(again['results']), 2)
        self.assertEqual({r['sha256'] for r in again['results']},
                         {doc.digest((self.projects / job.bundle).read_bytes()) for job in (first, second)})

    def test_concurrent_completion_publications_are_idempotent_or_conflict(self):
        file = self.workspace_design()
        publish = doc._publish_new
        for conflict in (False, True):
            with self.subTest(conflict=conflict):
                first = self.completed(file, name='first-output.json', job_id=f'concurrent-{conflict}')
                second = copy.copy(first)
                if conflict:
                    second.bundle = 'other-output.json'
                    (self.projects / second.bundle).write_bytes((self.projects / first.bundle).read_bytes())
                target = self.bridge.state_dir / 'runs' / (doc.digest(first.id.encode()) + '.json')
                ready = threading.Barrier(2)

                def together(temporary, destination):
                    if destination == target:
                        ready.wait(timeout=5)
                    return publish(temporary, destination)

                with mock.patch.object(doc, '_publish_new', side_effect=together):
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        futures = [pool.submit(self.bridge.record_completed, job) for job in (first, second)]
                        outcomes = []
                        for future in futures:
                            try:
                                outcomes.append(future.result(timeout=10))
                            except doc.DocumentConflict:
                                outcomes.append('conflict')
                self.assertCountEqual(outcomes, [True, 'conflict'] if conflict else [True, True])
                before = target.read_bytes()
                record = json.loads(before)
                self.assertEqual(record['job_id'], first.id)
                self.assertIn(record['project_file'], {first.bundle, second.bundle})
                accepted = first if record['project_file'] == first.bundle else second
                self.assertTrue(self.bridge.record_completed(accepted))
                self.assertEqual(target.read_bytes(), before)
                self.assertEqual(list(target.parent.glob('.fb-result-*.tmp')), [])

    def test_completion_readers_never_see_staged_partial_metadata(self):
        file = self.workspace_design()
        job = self.completed(file)
        staged, release = threading.Event(), threading.Event()
        publish = doc._publish_new

        def hold_publication(temporary, destination):
            staged.set()
            if not release.wait(10):
                raise AssertionError('test did not release publication')
            return publish(temporary, destination)

        with mock.patch.object(doc, '_publish_new', side_effect=hold_publication):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self.bridge.record_completed, job)
                try:
                    self.assertTrue(staged.wait(5))
                    self.assertEqual(self.bridge._completed(file['id']), ([], []))
                finally:
                    release.set()
                self.assertTrue(future.result(timeout=5))
        records, warnings = self.bridge._completed(file['id'])
        self.assertEqual([r['job_id'] for r in records], [job.id])
        self.assertEqual(warnings, [])

    def test_completed_record_rejects_linked_runs_directory(self):
        file = self.workspace_design()
        job = self.completed(file)
        self.bridge.state_dir.mkdir(parents=True)
        outside = self.root / 'outside-runs'
        outside.mkdir()
        try:
            (self.bridge.state_dir / 'runs').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('symbolic links unavailable')
        with self.assertRaises(doc.DocumentError):
            self.bridge.record_completed(job)
        self.assertEqual(list(outside.iterdir()), [])

    def test_named_result_replacement_cannot_reuse_old_provenance(self):
        file = self.workspace_design()
        first_job = self.completed(file)
        self.bridge.record_completed(first_job)
        edited = self.saved_edit(file)
        second_job = self.completed(edited, job_id="job-two")
        self.bridge.record_completed(second_job)
        saved = self.bridge.save(self.path, edited["id"], edited["hash"])
        self.assertEqual(len(saved["results"]), 1)
        self.assertEqual(saved["results"][0]["status"], "current")
        self.assertEqual(saved["results"][0]["design_sha256"], doc.design_digest(edited["design"]))
        self.assertTrue(saved["warnings"])

    def test_bound_save_skips_new_result_replaced_after_capture(self):
        file = self.workspace_design()
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        job = self.completed(saved['file'])
        self.bridge.record_completed(job)
        (self.projects / job.bundle).write_bytes(b"changed after capture")
        again = self.save_opened(saved)
        self.assertEqual(again["results"], [])
        self.assertEqual(doc.read(self.path)[0]["results"], [])
        self.assertTrue(any("not attached" in warning for warning in again["warnings"]))

    def test_save_as_keeps_existing_reference_when_recovered_cache_meets_sidecar_conflict(self):
        reference, raw = self.sidecar()
        self.write_document()
        opened = self.bridge.open(self.path)
        (self.projects / opened["results"][0]["project_file"]).unlink()
        target = self.root / "copy.fb"
        folder = self.root / "copy.results"
        folder.mkdir()
        conflict = folder / reference["file"]
        conflict.write_bytes(b"foreign content")
        copied = self.bridge.save(target, opened["file"]["id"], opened["file"]["hash"],
                                  document_id=opened["document"]["id"], save_as=True)
        self.assertEqual(doc.read(target)[0]["results"], [reference])
        self.assertEqual([result["status"] for result in copied["results"]], ["invalid"])
        self.assertTrue(any("unavailable" in warning for warning in copied["warnings"]))
        self.assertEqual(conflict.read_bytes(), b"foreign content")
        self.assertEqual((self.root / self.document["results_directory"] / reference["file"]).read_bytes(), raw)

    def test_legacy_and_damaged_input_snapshots_do_not_invent_provenance(self):
        file = self.workspace_design()
        job = self.completed(file)
        job.input_snapshot = None
        self.assertFalse(self.bridge.record_completed(job))
        job.input_snapshot = {"sha256": "0" * 64}
        with self.assertRaises(doc.DocumentError):
            self.bridge.record_completed(job)
        self.manager.list = lambda: [{"id": job.id, "model": file["id"], "status": "done", "bundle": job.bundle}]
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        self.assertEqual(saved["results"], [])
        self.assertTrue(any("source design was not recorded" in warning for warning in saved["warnings"]))

    def test_exported_old_named_run_survives_workspace_output_replacement(self):
        file = self.workspace_design()
        self.bridge.record_completed(self.completed(file))
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        edited = self.saved_edit(saved['file'])
        self.bridge.record_completed(self.completed(edited, job_id="newer-job"))
        again = self.save_opened(saved, edited)
        self.assertEqual(len(again["results"]), 2)
        self.assertEqual([r["status"] for r in again["results"]], ["stale", "current"])
        for result in again["results"]:
            self.assertEqual(doc.digest((self.projects / result["project_file"]).read_bytes()), result["sha256"])

    def test_imported_cache_corruption_is_not_exported_as_valid(self):
        self.sidecar()
        self.write_document()
        opened = self.bridge.open(self.path)
        (self.projects / opened["results"][0]["project_file"]).write_text("changed", encoding="utf-8")
        saved = self.save_opened(opened)
        self.assertEqual(saved["results"][0]["status"], "invalid")
        self.assertEqual(len(doc.read(self.path)[0]["results"]), 1)

    def test_existing_sidecar_is_never_overwritten_by_save(self):
        file = self.workspace_design()
        job = self.completed(file)
        self.bridge.record_completed(job)
        saved = self.bridge.save(self.path, file["id"], file["hash"])
        sidecar = self.path.parent / saved["document"]["results_directory"] / saved["results"][0]["file"]
        sidecar.write_bytes(b"foreign data")
        again = self.save_opened(saved)
        self.assertEqual(sidecar.read_bytes(), b"foreign data")
        self.assertEqual(again["results"][0]["status"], "invalid")

    @unittest.skipUnless(hasattr(os, "symlink"), "requires symbolic links")
    def test_linked_results_directory_does_not_block_design_recovery(self):
        self.sidecar()
        folder = self.root / self.document["results_directory"]
        other = self.root / "outside"
        folder.rename(other)
        try:
            folder.symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.write_document()
        opened = self.bridge.open(self.path)
        self.assertEqual(opened["file"]["design"], self.design)
        self.assertEqual(opened["results"][0]["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
