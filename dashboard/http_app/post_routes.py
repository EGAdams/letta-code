"""do_POST: the dashboard write-side route ladder.

Same late-binding rule as get_routes: reach into `server` through the module
object so monkeypatches and runtime rebinds stay visible.
"""
import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import datetime
from urllib.parse import urlparse

# Owned elsewhere, so imported from the owner rather than reached through `srv`
# (round 12). Modules, not names, wherever the thing is behaviour: a test then
# monkeypatches the owning module and this ladder sees it. Request models and
# ValidationError are types, so they come across directly.
import adw_prompts
import agent_progress_service
import codex_sync_status
import model_stats_mute
import remediation_dispatch
import ssh_connection_mute
import statement_review
import mazda_receptionist_service
import receptionist_alerts
import mazda_service
import sydney_service
import cashy_service
import yolanda_service
import liz_service
import toyota_service
from receptionist_sidecar import (IReceptionistTurnStream, ReceptionistAlertAckRequest, ReceptionistCompactRequest,
                                  SidecarTurnRequest)
from receptionist_work import http_api as receptionist_work_api
from scan_jobs import http_routes as scan_bridge_routes
from agent_thoughts import message_text as _msg_text
from agents import conversation_management
from chatgpt_provider_status import ChatGptProviderSwapRequest
from codex_sync_status import CodexSyncRequest, CodexSyncToggleRequest
from finance import eg_books_service, manual_entry
from finance.human_verification import HumanVerificationRequest
from health import frita
from hosts import LETTA_BASE_URL
from letta_code.runner import ConversationBusyError
from letta_code import streaming as conversation_streaming
from model_stats import reader as model_stats_reader
from model_stats_mute import ModelStatsMuteRequest
from monitoring import agent_bridge_poll_edit
from monitoring import worker_restart
from monitoring import terminal_clear
from monitoring import printer_panel
from monitoring import ssh_checks
from pydantic import ValidationError
from ssh_connection_mute import SshConnectionMuteRequest
from voice import (config, latency_log, note_factory, note_repository,
                   pipeline, receptionist)
from voice.note_models import NoteEditRequest, PartialVoiceCommand

from . import services as srv
from .models import safe_error
import notes_attachments
import notes_bridge
from . import voice_admission
from .registry import current_ports

# One turn endpoint per receptionist_team sidecar that has no brain choice of
# its own to make. Same engine, same handler; a new receptionist is one row
# here, never another copy of the route. Each entry looks its profile module's
# function up per request, so tests/http_app_harness.py can stub it.
# (/api/mazda-turn is separate: it chooses between her sidecar and Letta.)
RECEPTIONIST_TURN_ROUTES: dict[str, IReceptionistTurnStream] = {
    '/api/receptionist-turn': lambda request: toyota_service.stream_toyota_turn(request),
    '/api/sydney-turn': lambda request: sydney_service.stream_sydney_turn(request),
    '/api/yolanda-turn': lambda request: yolanda_service.stream_yolanda_turn(request),
    '/api/liz-turn': lambda request: liz_service.stream_liz_turn(request),
    '/api/cashy-turn': lambda request: cashy_service.stream_cashy_turn(request),
}

# The Input Options "Compact Conversation" button, per receptionist: her own
# sidecar model summarizes the conversation (see SidecarBridge.compact).
RECEPTIONIST_COMPACTS = {
    'toyota': lambda: toyota_service.compact(),
    'sydney': lambda: sydney_service.compact(),
    'yolanda': lambda: yolanda_service.compact(),
    'liz': lambda: liz_service.compact(),
    'cashy': lambda: cashy_service.compact(),
}


class PostRoutesMixin:
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(length)

        if path.startswith(scan_bridge_routes.PREFIX):
            return scan_bridge_routes.serve(self, 'POST', raw)
        if path.startswith(notes_bridge.PREFIX):
            status, response = notes_bridge.dispatch(
                'POST', self.path,
                {name.lower(): value for name, value in self.headers.items()},
                str(self.client_address[0]), raw)
            return self._write(response, 'application/json', status)

        # /api/voice carries a binary audio blob — handle before decoding as text.
        if path == '/api/voice':
            return self._handle_voice(raw)

        body = raw.decode('utf-8', errors='replace')

        work_routes = {
            '/api/receptionist-work': receptionist_work_api.execute,
            '/api/receptionist-work/claim': receptionist_work_api.claim,
            '/api/receptionist-training/expense-search': receptionist_work_api.training_search,
            '/api/receptionist-training/expense-edit': receptionist_work_api.training_edit,
            '/api/alert-remediation/dispatch': remediation_dispatch.dispatch,
            '/api/agent-progress/assign': lambda data: agent_progress_service.service().assign(data),
        }
        if path in work_routes:
            try:
                return self.json_response(work_routes[path](json.loads(body)))
            except (ValueError, ValidationError) as exc:
                return self.error_response(str(exc), 400)
            except Exception as exc:
                return self.error_response(str(exc), 503)

        if path == '/api/claude-log':
            try:
                data = json.loads(body)
                srv._append_json(srv.CLAUDE_LOG_FILE, srv._claude_log_lock, {
                    'date': data.get('date', datetime.now().isoformat()),
                    'type': data.get('type', 'assistant_message'),
                    'text': data.get('text', ''),
                })
                return self.json_response({'ok': True})
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/claude-toollog':
            try:
                data = json.loads(body)
                srv._append_json(srv.CLAUDE_TOOL_LOG_FILE, srv._claude_tool_log_lock, {
                    'date': data.get('date', datetime.now().isoformat()),
                    'type': data.get('type', 'tool_call'),
                    'text': data.get('text', ''),
                }, maxlen=200)
                return self.json_response({'ok': True})
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/latency-log':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            if not isinstance(data, dict):
                return self.error_response('Invalid JSON', 400)
            latency_log.append(data)
            return self.json_response({'ok': True})

        if path == '/api/codex-sync-now':
            try:
                req = CodexSyncRequest.model_validate(json.loads(body) if body.strip() else {})
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            return self.json_response(codex_sync_status.run_codex_sync_now(req.source).model_dump(mode='json'))

        if path == '/api/codex-sync-toggle':
            try:
                req = CodexSyncToggleRequest.model_validate(json.loads(body) if body.strip() else {})
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            return self.json_response(codex_sync_status.toggle_codex_sync(req.enabled).model_dump(mode='json'))

        if path == '/api/chatgpt-provider-account':
            try:
                req = ChatGptProviderSwapRequest.model_validate(json.loads(body) if body.strip() else {})
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            return self.json_response(srv.set_chatgpt_provider_account(req.source).model_dump(mode='json'))

        if path == '/api/mazda-mode':
            # A preference, not a command: this decides who reads the NEXT
            # scanned document. Nothing in flight is re-dispatched or recalled.
            try:
                data = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.set_mazda_mode(data))

        if path == '/api/model-stats-mute':
            try:
                req = ModelStatsMuteRequest.model_validate(json.loads(body) if body.strip() else {})
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            model_stats_mute.set_muted(req.source, req.muted)
            return self.json_response(model_stats_mute.apply_mute_overlay(
                model_stats_reader.model_stats(req.source), req.source))

        if path == '/api/ssh-connection-mute':
            try:
                req = SshConnectionMuteRequest.model_validate(json.loads(body) if body.strip() else {})
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            ssh_connection_mute.set_muted(req.key, req.muted)
            cfg = ssh_checks.get_ssh_connection(req.key)
            if not cfg:
                return self.json_response({'ok': False, 'muted': req.muted, 'error': 'unknown connection'})
            h = ssh_checks.cached_ssh_health(cfg)
            status = 'up' if h.get('ok') else 'down'
            return self.json_response(ssh_connection_mute.apply_mute_overlay(
                {'key': cfg['key'], 'name': cfg['name'], 'status': status}, req.key))

        if path == '/api/agent-bridge-poll/settings':
            # The worker's own ADW validates, backs up, writes and restarts.
            try:
                data = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            if not isinstance(data, dict):
                return self.error_response('Expected a JSON object', 400)
            return self.json_response(agent_bridge_poll_edit.save_poll_settings(data))

        if path == '/api/worker-activity/restart':
            if body.strip() not in ('', '{}'):
                return self.error_response('Restart accepts no body', 400)
            return self.json_response(worker_restart.restart(self.headers.get('Authorization')))

        if path in ('/api/printer/test-print', '/api/printer/cancel'):
            # Shape only here; adws/adw_printer.py owns every printing rule.
            try:
                data = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            if not isinstance(data, dict):
                return self.error_response('Expected a JSON object', 400)
            if path == '/api/printer/test-print':
                return self.json_response(printer_panel.start_test_print(data))
            return self.json_response(printer_panel.cancel_job(data))

        if path == '/api/printer/attachment-print':
            # Shape only here; adws/adw_printer.py owns every printing rule.
            # notes_attachments resolves and re-verifies the PDF's sha256
            # before its path ever reaches the printer workflow -- never the
            # note's Markdown, and never a browser print dialog.
            try:
                data = json.loads(body) if body.strip() else {}
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            if not isinstance(data, dict):
                return self.error_response('Expected a JSON object', 400)

            def resolve(payload):
                notes_dir = str(note_repository.build_note_repository().directory)
                return notes_attachments.resolve_for_print(notes_dir, payload)

            return self.json_response(printer_panel.start_document_print(data, resolve))

        if path == '/api/server-action':
            try:
                data = json.loads(body)
                server = data.get('server', '')
                action = data.get('action', '')

                if action == 'start' and server == 'executor':
                    result = srv.start_executor_server()
                    return self.json_response(result)

                if action == 'start' and server == 'logger-api':
                    result = srv.start_logger_api()
                    return self.json_response(result)

                if action == 'start' and server == 'frita-executor':
                    result = srv.start_frita_executor()
                    return self.json_response(result)

                if action == 'deploy' and server == 'dashboard':
                    # Keyboard-free deploy: pull the current branch + self-restart.
                    result = srv.deploy_dashboard()
                    return self.json_response(result)

                if action in ('start', 'restart') and server == 'dashboard':
                    result = srv.restart_dashboard_server()
                    return self.json_response(result)

                # Generic restart — every Server Management entry is restartable
                # from the UI so the user never needs the command line.
                if action == 'restart':
                    return self.json_response(srv.restart_server(server))

                return self.json_response({'ok': False, 'text': f'Unknown action: {action} for {server}'})
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/tts':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            result = srv.synthesize_speech(data.get('text', ''),
                                       voice=data.get('voice'))
            if not result.get('ok'):
                return self.json_response(result)
            return self.serve_file(result['path'], content_type='audio/mpeg')

        if path == '/api/scanner-scan':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(
                current_ports().scanner.run(data.get('scanner', '')))

        if path == '/api/scanner-clear-verification':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            result = current_ports().scanner.clear_verification_lock(
                data.get('scanner', ''))
            return self.json_response(result)

        if path == '/api/terminal-clear':
            return self.json_response(terminal_clear.clear())

        if path == '/api/scanner-archive-path':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            scanner_key = data.get('scanner', '')
            intake = srv.get_scanner_intake(scanner_key)
            if not intake:
                return self.json_response({'ok': False, 'error': 'No intake found'})
            try:
                displayed_expense_id = int(data.get('expense_id') or 0)
            except (TypeError, ValueError):
                displayed_expense_id = 0
            rows = srv._fetch_expenses_by_ids(
                [displayed_expense_id] if displayed_expense_id > 0
                else (intake.get('expense_ids') or []))
            archive_file = ''
            if displayed_expense_id > 0 and rows:
                row = rows[0]
                archive_file = srv._resolve_expense_receipt_path(
                    row.get('date'), str(abs(float(row.get('amount') or 0))),
                    row.get('receipt_url')) or ''
            if not archive_file:
                archive_file = srv.scanner_intake_archive_path(intake, rows)
            # The result above is the specific filed document (a file, not a
            # directory) - the archive-verification terminal needs to `cd`
            # into its containing folder to `ls -a` the sibling documents/
            # receipts, not the file itself.
            archive_path = os.path.dirname(archive_file) if archive_file else ''
            if archive_path and os.path.isdir(archive_path):
                return self.json_response({
                    'ok': True,
                    'archive_path': archive_path,
                    'archive_name': os.path.basename(archive_file),
                })
            return self.json_response({'ok': False, 'error': 'Archive path not found'})

        if path == '/api/fix-printer':
            return self.json_response(current_ports().scanner.fix_printer())

        if path == '/api/process-document':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.process_scanned_document(
                data.get('scanner', ''),
                org_id=data.get('org_id', 1),
                engine=data.get('engine', 'gemini'),
                statement_metadata=data.get('statement_metadata'),
                doc_kind_override=data.get('doc_kind_override'),
            ))

        if path == '/api/process-pdf':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.process_pdf_document(
                data.get('file_path', ''),
                label=data.get('label'),
                org_id=data.get('org_id', 1),
                engine=data.get('engine', 'gemini'),
            ))

        if path == '/api/reprocess-report':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.reprocess_report(
                srv._resolve_report_path_alias(data.get('report_url', ''))))

        if path == '/api/expense-stored':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.record_stored_expense(data))

        # The dialog's OK / Save button: re-run the store for one quarantined
        # statement, with any human-supplied amounts filled in. A failure keeps
        # the item queued so the dialog reappears.
        if path == '/api/statement-review-resolve':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            review_id = data.get('id')
            if not review_id:
                return self.error_response('Missing review id', 400)
            ok, payload = statement_review.resolve_review(
                review_id, amounts=data.get('amounts'))
            if ok:
                srv.merge_statement_review_result(payload)
            return self.json_response({'ok': ok, **payload})

        if path == '/api/manual-receipt-entry':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.submit_manual_receipt_entry(data))

        # The Add Expense page's Save All -- the same insert rules as
        # /api/manual-receipt-entry, minus everything that requires a file
        # (see finance/manual_expense_intake.py).
        if path == '/api/add-expense-entry':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(
                current_ports().expense.submit_manual_expense_entry(data))

        # EG Finances' Set Category dialog. EG's own books only: the ROL
        # report dialog's endpoints write nonprofit_finance, so this is a
        # separate door, and finance/eg_categorize.py refuses the ROL database.
        if path == '/api/eg-finance/set-category':
            try:
                return self.json_response(eg_books_service.set_category(json.loads(body)))
            except (ValueError, ValidationError, LookupError) as exc:
                return self.error_response(str(exc), 400)
            except PermissionError as exc:
                return self.error_response(str(exc), 403)
            except Exception as exc:
                return self.error_response(str(exc), 503)

        # The Edit Expense button's two calls: find an already-stored row, then
        # correct it. Save All only ever inserts, so these are the write path
        # for everything that was typed wrong the first time.
        if path == '/api/expense-search':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.search_stored_expenses(data))

        if path == '/api/expense-category-vendor':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(current_ports().expense.create_category_vendor(data))

        if path == '/api/expense-edit':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(current_ports().expense.edit_stored_expense(data))

        # The other two things a Verified Transactions row can now ask for.
        # Both are id-only asks: what to remove, and what to tax. The
        # confirmation dialog and the tax rate live where each belongs -- the
        # dialog in the browser, the rate in finance/sales_tax.py.
        if path == '/api/expense-delete':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.delete_stored_expense(data))

        # The Edit Expense dialog's Prev/Next Record buttons -- the adjacent
        # row by id across the whole expenses table, not the current search
        # results.
        if path == '/api/expense-neighbor':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(
                current_ports().expense.neighbor_stored_expense(data))

        if path == '/api/expense-add-tax':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.add_sales_tax_to_expense(data))

        if path == '/api/manual-receipt-entry-preview':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            image_path = str(data.get('image_path') or '').strip()
            if not image_path:
                return self.error_response('Missing image_path', 400)
            engine = str(data.get('engine') or 'local').strip()
            if engine not in manual_entry.PREVIEW_ENGINES:
                return self.error_response(f'Unsupported engine: {engine}', 400)
            # The category namer translates the vendor's leaf category
            # ("Housing Gas Bill") into the reporting-bucket label the form's
            # dropdown is built from ("Housing Payment & Upkeep"). Without it
            # the dropdown silently ignored a correctly-resolved category.
            ok, payload = manual_entry.preview_receipt_parse(
                image_path, engine=engine,
                category_namer=srv.taxonomy_category_namer())
            return self.json_response({'ok': ok, **payload})

        # The statement pair, alongside the receipt endpoints above: the same
        # form serves both document kinds, and which pair it calls is decided
        # by what the document IS, not by how many rows are on screen.
        # Three explicit receipt-reading intents, implemented as injected
        # strategies behind one typed boundary.
        if path == '/api/receipt-read':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.read_receipt_document(data))

        if path == '/api/manual-statement-breakup':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.break_up_statement_document(data))

        if path == '/api/manual-statement-entry':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.submit_manual_statement_entry(data))

        if path == '/api/manual-receipt-entry-archive-preview':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.preview_manual_entry_archive_path(data))

        if path == '/api/intake-status':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            result = srv.record_intake_status(data)
            return self.json_response(result)

        if path == '/api/intake-halt':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.record_intake_halt(data))

        if path == '/api/intake-halt-ack':
            return self.json_response(srv.acknowledge_intake_halt())

        if path in ('/api/adw-prompt', '/api/adw-prompt-answer',
                    '/api/adw-prompt-withdraw'):
            try:
                data = json.loads(body or '{}')
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            handler = {
                '/api/adw-prompt': adw_prompts.create_prompt,
                '/api/adw-prompt-answer': adw_prompts.answer_prompt,
                '/api/adw-prompt-withdraw': adw_prompts.withdraw_prompt,
            }[path]
            result = handler(data)
            if not result.get('ok'):
                return self.error_response(result.get('error', 'refused'), 400)
            return self.json_response(result)

        if path == '/api/route-detect':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            from router.classify import build_router_strategy
            result = build_router_strategy().classify(data.get('text', ''))
            return self.json_response({'ok': True, **result})

        if path == '/api/receptionist-intent':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            transcript = data.get('text', '')
            if not isinstance(transcript, str):
                return self.error_response('text must be a string', 400)
            return self.json_response(receptionist.build_receptionist_strategy().evaluate(transcript))

        # ── Note-command channel (Toyota's command box) ──────────────────────
        # Two stages, deliberately separate endpoints: the browser asks "is the
        # instruction finished?" on every finalized speech fragment, then asks
        # to apply it exactly once. See voice/note_service.py.
        if path == '/api/note-command-complete':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            text = data.get('text', '')
            if not isinstance(text, str):
                return self.error_response('text must be a string', 400)
            decision = note_factory.note_command_service().assess(PartialVoiceCommand(text=text))
            return self.json_response({'ok': True, **decision.model_dump()})

        if path == '/api/note-command-apply':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            note = data.get('note', '')
            command = data.get('command', '')
            if not isinstance(note, str) or not isinstance(command, str):
                return self.error_response('note and command must be strings', 400)
            try:
                request = NoteEditRequest(note=note, command=command)
            except ValidationError:
                return self.error_response('command must not be blank', 400)
            outcome = note_factory.note_command_service().apply(request)
            return self.json_response({'ok': True, **outcome.model_dump()})

        if path == '/api/note-save':
            # Toyota's "Save Note" button: the user already decided to save,
            # so this writes the text straight to disk with no LLM
            # interpretation step (unlike note-command-apply above).
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            note = data.get('note', '')
            filename = data.get('filename', '')
            if not isinstance(note, str) or not isinstance(filename, str):
                return self.error_response('note and filename must be strings', 400)
            if not note.strip():
                return self.json_response({'ok': False, 'error': 'Nothing to save.'})
            try:
                saved = note_repository.build_note_repository().save(note, filename)
            except OSError as exc:
                return self.json_response({'ok': False, 'error': f'Could not save the note: {exc}'})
            return self.json_response({'ok': True, 'filename': saved.filename, 'path': saved.path,
                                       'revision': note_repository.build_note_repository().revision(saved.filename)})

        if path == '/api/note-write':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            filename = data.get('filename', '')
            note = data.get('note', '')
            expected_revision = data.get('expected_revision', '')
            if not isinstance(filename, str) or not isinstance(note, str):
                return self.error_response('filename and note must be strings', 400)
            if not filename.strip():
                return self.error_response('filename is required', 400)
            try:
                revision = note_repository.build_note_repository().write(
                    filename, note, expected_revision)
            except FileExistsError:
                return self.error_response('Note changed elsewhere; reload before saving', 409)
            except (FileNotFoundError, ValueError):
                return self.error_response('Note not found', 404)
            except OSError as exc:
                # A real disk failure (permissions, full disk) is not "not found":
                # say what happened so the Notes page can show it.
                return self.error_response(f'Could not save the note: {exc.strerror or exc}', 500)
            return self.json_response({'ok': True, 'filename': filename, 'revision': revision})

        if path == '/api/agent-model':
            try:
                data = json.loads(body)
                lid = srv.letta_id_for(data.get('agent', ''))
                model = data.get('model', '')
                if not lid:
                    return self.json_response({'ok': False, 'error': 'not a Letta agent'})
                cur = srv.letta_get(f'/v1/agents/{lid}', timeout=15) or {}
                cur_handle = (cur.get('llm_config') or {}).get('handle') or ''
                if model not in srv.agent_model_options(cur_handle):
                    return self.json_response({'ok': False, 'error': f'model {model!r} is not in the allowed list'})
                # AGENT_MODEL_OPTIONS names each family's bare provider row
                # (e.g. 'chatgpt-plus-pro/...'), but the agent's actual
                # provider may carry a per-human suffix ('chatgpt-plus-pro-mom').
                # A same-family model swap must keep that exact provider row --
                # otherwise it would silently move the agent back onto whichever
                # account the bare handle names.
                cur_provider = (cur.get('llm_config') or {}).get('provider_name') or ''
                req_provider, _, req_model_id = model.partition('/')
                if cur_provider and cur_provider != req_provider and cur_provider.startswith(req_provider):
                    model = f'{cur_provider}/{req_model_id}'
                req = urllib.request.Request(
                    f'{LETTA_BASE_URL}/v1/agents/{lid}',
                    data=json.dumps({'model': model}).encode(),
                    headers={'Content-Type': 'application/json'},
                    method='PATCH',
                )
                with urllib.request.urlopen(req, timeout=30) as r:
                    resp = json.loads(r.read().decode())
                new_handle = (resp.get('llm_config') or {}).get('handle') or model
                return self.json_response({'ok': True, 'model': new_handle})
            except urllib.error.HTTPError as e:
                return self.json_response({'ok': False, 'error': f'letta {e.code}: {e.read().decode()[:200]}'})
            except Exception as e:
                return self.json_response({'ok': False, 'error': str(e)})

        if path == '/api/agent-oauth-account':
            try:
                data = json.loads(body)
                return self.json_response(
                    srv.patch_agent_oauth_account(data.get('agent', ''), data.get('provider', '')))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            except urllib.error.HTTPError as e:
                return self.json_response({'ok': False, 'error': f'letta {e.code}: {e.read().decode()[:200]}'})
            except Exception as e:
                return self.json_response({'ok': False, 'error': str(e)})

        if path == '/api/claude-sdk-account':
            try:
                data = json.loads(body)
                return self.json_response(
                    frita.set_claude_sdk_account(data.get('account', '')))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            except Exception as e:
                return self.json_response({'ok': False, 'error': str(e)})

        if path == '/api/agent-voice':
            try:
                data = json.loads(body)
                return self.json_response(
                    srv.patch_agent_voice(data.get('agent', ''), data.get('voice', '')))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            except urllib.error.HTTPError as e:
                return self.json_response(
                    {'ok': False, 'error': f'letta {e.code}: {e.read().decode()[:200]}'})
            except Exception as e:
                return self.json_response({'ok': False, 'error': str(e)})

        if path == '/api/agent-compact':
            try:
                data = json.loads(body)
                return self.json_response(conversation_management.compact(data.get('agent', '')))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/receptionist-compact':
            try:
                request = ReceptionistCompactRequest.model_validate_json(body)
            except ValidationError as e:
                return self.error_response(f'invalid request: {e}', 400)
            return self.json_response(RECEPTIONIST_COMPACTS[request.agent]())

        if path == '/api/receptionist-alerts/ack':
            try:
                request = ReceptionistAlertAckRequest.model_validate_json(body)
            except ValidationError as e:
                return self.error_response(f'invalid request: {e}', 400)
            alert_sources = receptionist_alerts.sources()
            if request.agent not in alert_sources:
                return self.error_response(f'invalid request: no alert source named {request.agent!r}', 400)
            return self.json_response(receptionist_alerts.acknowledge(request, alert_sources))

        if path == '/api/agent-reset-messages':
            try:
                data = json.loads(body)
                return self.json_response(
                    conversation_management.reset_messages(data.get('agent', '')))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/test':
            try:
                data = json.loads(body)
                agent_id = data.get('agent', '')
                text = data.get('text', '')

                if agent_id == 'agent-claude':
                    srv._clear_json(srv.CLAUDE_LOG_FILE, srv._claude_log_lock)
                    srv._clear_json(srv.CLAUDE_TOOL_LOG_FILE, srv._claude_tool_log_lock)
                    return self.json_response({'replies': [{'type': 'assistant_message', 'text': f'[stub] {agent_id} got: {text}'}]})

                lid = srv.letta_id_for(agent_id)
                if lid:
                    reset_req = urllib.request.Request(
                        f'{LETTA_BASE_URL}/v1/agents/{lid}/reset-messages',
                        data=json.dumps({'add_default_initial_messages': False}).encode(),
                        headers={'Content-Type': 'application/json'},
                        method='PATCH',
                    )
                    try:
                        with urllib.request.urlopen(reset_req, timeout=10):
                            pass
                    except Exception:
                        pass

                    # Send a real message to the Letta agent
                    payload = json.dumps({
                        'messages': [{'role': 'user', 'content': text}],
                        'stream': False,
                    }).encode()
                    req = urllib.request.Request(
                        f'{LETTA_BASE_URL}/v1/agents/{lid}/messages',
                        data=payload,
                        headers={'Content-Type': 'application/json'},
                        method='POST',
                    )
                    try:
                        # Jeri may delegate to a Mazda minion via send_letta_message,
                        # which blocks on run_claude_code_sdk (up to a 300s subprocess
                        # timeout). Give the round trip enough headroom that a slow
                        # delegation doesn't look like a dashboard timeout.
                        with urllib.request.urlopen(req, timeout=330) as r:
                            resp = json.loads(r.read().decode())
                        replies = []
                        for m in resp.get('messages', []):
                            if m.get('message_type') == 'assistant_message':
                                replies.append({'type': 'assistant_message', 'text': _msg_text(m)})
                        if not replies:
                            # The agent ended its turn without a final assistant_message
                            # (e.g. it ran a tool and stopped). Fall back to showing
                            # the last tool call/return so the user sees what happened
                            # instead of a bare "(no reply)".
                            for m in resp.get('messages', []):
                                mtype = m.get('message_type')
                                if mtype in ('tool_call_message', 'tool_return_message', 'reasoning_message'):
                                    replies.append({'type': mtype, 'text': _msg_text(m)})
                        srv.clear_agent_send_error(lid)
                        return self.json_response({'replies': replies or [{'type': 'assistant_message', 'text': '(no reply)'}]})
                    except Exception as e:
                        err_text = str(e)
                        srv.record_agent_send_error(lid, safe_error(err_text))
                        return self.json_response({'replies': [{'type': 'error', 'text': safe_error(err_text)}]})
                return self.json_response({'replies': [{'type': 'assistant_message', 'text': f'[stub] {agent_id} got: {text}'}]})
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/letta-code-message':
            try:
                data = json.loads(body)
                return self.json_response(srv.run_letta_code_message(
                    data.get('agent', ''), data.get('text', ''),
                    conversation_id=data.get('conversation_id') or None))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            except ValueError as e:
                return self.error_response(str(e), 400)
            except subprocess.TimeoutExpired:
                return self.error_response('Mazda took too long to answer', 504)
            except ConversationBusyError as e:
                return self.error_response(str(e), 409)
            except Exception as e:
                return self.error_response(str(e), 502)
        if path == '/api/letta-code-stream':
            try:
                request = conversation_streaming.ConversationStreamRequest.model_validate_json(body)
                records = conversation_streaming.stream_letta_code_message(request)
                return self.ndjson_response(records)
            except ValidationError as e:
                return self.error_response(f'invalid request: {e}', 400)
            except ValueError as e:
                return self.error_response(str(e), 400)
            except Exception as e:
                return self.error_response(str(e), 502)
        if path in RECEPTIONIST_TURN_ROUTES:
            # A receptionist_team sidecar: Toyota's other brain, or Sydney (the
            # same engine as --agent sydney). LanceDB memory plus delegation;
            # same NDJSON envelope as /api/letta-code-stream, so the browser
            # uses one adapter. See receptionist_sidecar.SidecarBridge.
            try:
                request = SidecarTurnRequest.model_validate_json(body)
            except ValidationError as e:
                return self.error_response(f'invalid request: {e}', 400)
            return self.ndjson_response(RECEPTIONIST_TURN_ROUTES[path](request))
        if path == '/api/mazda-turn':
            # Mazda's agent page, from whichever brain is up: her
            # receptionist_team sidecar when it answers, otherwise her Letta
            # CLI stream with the LanceDB memory she shares with Toyota
            # composed in front of each message. One request shape and one
            # envelope either way -- see mazda_receptionist_service.stream_turn.
            try:
                request = mazda_service.MazdaTurnRequest.model_validate_json(body)
            except ValidationError as e:
                return self.error_response(f'invalid request: {e}', 400)
            return self.ndjson_response(mazda_receptionist_service.stream_turn(request))
        if path == '/api/headless-prompt':
            # Headless mode: run letta -p with JSON output (no terminal UI noise)
            # Used by "Ask Mazda" to get clean, readable output without ANSI codes
            try:
                data = json.loads(body)
                agent_id = data.get('agent', '')
                prompt_text = data.get('prompt', '')
                if not prompt_text.strip():
                    return self.json_response({'ok': False, 'error': 'prompt is required'})
                return self.json_response(srv.run_letta_headless(agent_id, prompt_text))
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)

        if path == '/api/human-verify-expense':
            try:
                request = HumanVerificationRequest.model_validate(json.loads(body))
            except (json.JSONDecodeError, ValidationError) as exc:
                return self.error_response(f'invalid request: {exc}', 400)
            result = current_ports().category.mark_human_verified(request)
            return self.json_response(
                result.model_dump(mode='json') if hasattr(result, 'model_dump') else result)

        if path == '/api/recategorize-expense':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.recategorize_expense(
                data.get('date', ''),
                data.get('signed_amount', ''),
                data.get('vendor_key', ''),
                data.get('reporting_category', ''),
                data.get('description', ''),
                srv._resolve_report_path_alias(data.get('report_path', '')),
                data.get('expense_id'),
            ))

        if path == '/api/undo-recategorize-expense':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(
                srv.undo_recategorize_expense(data.get('undo_token', '')))

        if path == '/api/set-receipt-vendor':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.set_receipt_vendor(
                data.get('expense_id'), data.get('vendor_key', '')))

        if path == '/api/receipt-lookup':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.lookup_receipt(
                data.get('date', ''),
                data.get('signed_amount', ''),
                data.get('vendor_key', ''),
                data.get('description', ''),
                srv._resolve_report_path_alias(data.get('report_path', '')),
                data.get('expense_id'),
            ))

        if path == '/api/supporting-documents':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.lookup_supporting_documents(
                data.get('date', ''),
                data.get('signed_amount', ''),
                data.get('vendor_key', ''),
                data.get('description', ''),
                # Raw, NOT alias-resolved: the alias collapses a scanner /
                # intake-mode page to '' (correct for row recolor, which has no
                # file to rewrite), and that erased the only clue to which
                # scanned document the row's page was built from.
                data.get('report_path', ''),
                data.get('expense_id'),
            ))

        if path == '/api/open-supporting-document':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.open_supporting_document(
                data.get('date', ''),
                data.get('signed_amount', ''),
                data.get('vendor_key', ''),
                data.get('document_type', ''),
                data.get('description', ''),
                data.get('expense_id'),
                data.get('report_path', ''),  # raw — see /api/supporting-documents
                bool(data.get('wait_for_highlight', False)),
            ))

        if path == '/api/receipts-present':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.receipts_present(data.get('rows', [])))

        if path == '/api/scanned-statements-present':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(
                srv.scanned_statements_present(data.get('rows', [])))

        if path == '/api/save-expense-notes':
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return self.error_response('Invalid JSON', 400)
            return self.json_response(srv.save_expense_notes(
                data.get('date', ''),
                data.get('signed_amount', ''),
                data.get('vendor_key', ''),
                data.get('description', ''),
                data.get('notes', ''),
                data.get('expense_id'),
            ))

        self.send_error(404)

    def _handle_voice(self, audio_bytes):
        filename = self.headers.get('X-Filename', 'audio.webm')
        requested_backend = self.headers.get('X-Voice-Media-Backend')
        if requested_backend:
            agent_id = self.headers.get('X-Voice-Agent-Id')
            if (requested_backend != 'pipecat'
                    or not voice_admission.VOICE_MEDIA.admits(agent_id)):
                return self.json_response({
                    'ok': False, 'error': 'voice media pilot is unavailable for this agent',
                })
            media = pipeline.build_pipeline('pipecat')
        else:
            media = pipeline.build_pipeline()
        result = pipeline.handle_voice_upload(
            media, audio_bytes, filename)
        if result.get('ok'):
            srv._append_json(srv.VOICE_LOG_FILE, srv._voice_log_lock, {
                'date': datetime.now().isoformat(),
                'raw': result.get('raw_transcript', ''),
                'cleaned': result.get('cleaned_text', ''),
            })
        return self.json_response(result)
