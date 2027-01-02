"""do_GET: the dashboard read-side route ladder.

References into `server` go through the module object (`srv.name`) rather than
`from server import name`, so late rebinds and test monkeypatches on `server`
are still seen here — the ladder is a view onto server's live state, not a
snapshot of it.
"""
import os
from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlparse

# Names whose owning module is not server.py are imported from that module, not
# reached through `srv`. Modules rather than names, so a test still monkeypatches
# the owner (rule 3) and a runtime rebind is still seen — `from x import f` would
# snapshot f here and quietly neuter both.
import adw_prompts
from adw_debugger import feed as adw_debugger_feed
import codex_sync_status
import document_annotation
import model_stats_mute
import ssh_connection_mute
import statement_review
import receptionist_alerts
import remediation_dispatch
import toyota_service
from voice import note_repository
import notes_activity
import notes_attachments
import notes_bridge
from receptionist_work import http_api as receptionist_work_api
from scan_jobs import http_routes as scan_bridge_routes
from agents import conversation_management
from finance import add_expense_page
from finance import eg_books_service
from health import (
    claude_sdk_activity,
    claude_sdk_token_rate,
    codex_watchdog_status,
    failures,
    frita,
    mazda_tools,
)
from model_stats import assignments as model_stats_assignments
from model_stats import reader as model_stats_reader
from model_stats.sources import MODEL_STAT_SOURCES
import agent_progress_service
from monitoring import log_files, pc_metrics, server_lifecycle, ssh_checks, win10_node
from monitoring import wsl_interop_entry
from monitoring import agent_bridge_poll
from monitoring import model_registry
from monitoring import printer_panel
from monitoring import live_activity
from monitoring import worker_activity
from monitoring import supervisor_health
from monitoring import service_management
from monitoring.pc_metrics import PC_MONITORS
from monitoring.ssh_checks import SSH_CONNECTIONS
from monitoring.win10_node import WIN10_CONTAINERS
from paths import ADW_GENERATED_DIR, HERE, REPO_ROOT
from intake.statuses import ScannerIntakeStatusResponse

from . import nav_status
from . import services as srv
from . import voice_admission
from .models import safe_error
from .registry import current_ports
from .static_files import resolve_static_asset

#: URL prefix for ADW-generated report pages (see paths.ADW_GENERATED_DIR).
ADW_GENERATED_URL_PREFIX = '/adw_generated'


class GetRoutesMixin:
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        agent_id = query.get('agent', [''])[0]

        if path == '/api/service-management':
            return self.json_response(service_management.service_management_payload())

        if path.startswith(scan_bridge_routes.PREFIX):
            return scan_bridge_routes.serve(self, 'GET')
        if path.startswith(notes_bridge.PREFIX):
            status, body = notes_bridge.dispatch(
                'GET', self.path,
                {name.lower(): value for name, value in self.headers.items()},
                str(self.client_address[0]))
            return self._write(body, 'application/json', status)
        if path == '/api/receptionist-alerts':
            return self.json_response(receptionist_alerts.collect())
        if path == '/api/receptionist-work':
            return self.json_response(receptionist_work_api.state())
        if path == '/api/receptionist-work/trace':
            try:
                return self.json_response(receptionist_work_api.trace(query.get('run', [''])[0]))
            except (ValueError, OSError) as exc:
                return self.error_response(str(exc), 404)
        if path == '/api/receptionist-training/expense-categories':
            try:
                return self.json_response(receptionist_work_api.training_categories())
            except Exception as exc:
                return self.error_response(str(exc), 503)
        if path == '/api/receptionist-training/document':
            try:
                document = receptionist_work_api.document_path(query.get('path', [''])[0])
                import mimetypes
                return self.serve_file(str(document), mimetypes.guess_type(str(document))[0] or 'application/octet-stream')
            except ValueError as exc:
                return self.error_response(str(exc), 404)

        if path == '/api/terminal':
            return self.handle_terminal_ws(query)

        if path == '/api/live':
            return self.handle_live_ws()

        if path == '/api/code-status':
            return self.json_response(srv.get_code_status())
        if path == '/api/nav-status':
            # Polled by DomNavLiveSync (js/implementation/dom-nav-live-sync.js)
            # so an already-open dashboard notices a sidebar change itself.
            return self.json_response(nav_status.nav_signature_payload())
        if path == '/api/agents':
            return self.json_response(srv.build_agent_list(force_refresh=query.get('refresh', ['0'])[0] == '1'))

        if path == '/api/dashboard-config':
            from voice import config as voice_config
            return self.json_response({
                'mailing_address': voice_config.MAILING_ADDRESS,
                'mailing_city_state': voice_config.MAILING_CITY_STATE,
                'street_address_required': not bool(voice_config.MAILING_ADDRESS),
            })

        if path in (notes_attachments.BROWSER_LIST, notes_attachments.BROWSER_FILE):
            repository = note_repository.build_note_repository()
            status, body, ctype, headers = notes_attachments.serve(
                str(repository.directory), path, query, notes_activity.record)
            return self._write(body, ctype, status, headers)

        if path == '/api/notes':
            repository = note_repository.build_note_repository()
            filename = query.get('filename', [''])[0]
            try:
                if filename:
                    note = repository.read(filename)
                    return self.json_response({'ok': True, 'filename': filename,
                                               'note': note,
                                               'revision': repository.revision(filename)})
                if query.get('diagnostic', ['0'])[0] == '1':
                    return self.json_response({
                        'ok': True,
                        'notes_dir': str(repository.directory),
                        'notes': repository.list(),
                        'instruction': 'Open a candidate by filename before editing it; no file is selected automatically.',
                    })
                names = repository.list()
                # Same cheap sha256 the single-note read already returns, bundled
                # per filename so the browser's unread-row detection (notes.js)
                # never needs an extra round trip per note. A note that loses a
                # race with a concurrent delete is just omitted here rather than
                # failing the whole listing.
                revisions = {}
                for name in names:
                    try:
                        revisions[name] = repository.revision(name)
                    except (OSError, ValueError):
                        continue
                return self.json_response({'ok': True, 'notes': names, 'revisions': revisions})
            except (OSError, ValueError):
                return self.error_response('Note not found', 404)

        if path == '/api/agent-model':
            lid = srv.letta_id_for(agent_id)
            if not lid:
                return self.json_response({'ok': False, 'error': 'not a Letta agent', 'options': []})
            return self.json_response(
                srv.agent_model_payload(lid, pending_provider=query.get('provider', [''])[0]))

        if path == '/api/agent-oauth-account':
            lid = srv.letta_id_for(agent_id)
            if not lid:
                return self.json_response({'ok': False, 'error': 'not a Letta agent', 'current': '', 'options': []})
            return self.json_response(
                srv.agent_oauth_account_payload(lid, pending_model=query.get('model', [''])[0]))

        if path == '/api/model-stats-agents':
            return self.json_response(
                srv.model_stats_agents_payload(force_refresh=query.get('refresh', ['0'])[0] == '1'))

        if path == '/api/mazda-tool-reconciliation':
            # The System Status landing panel. Answers one question: does the
            # Mazda agent carry every tool its MCP server serves?
            return self.json_response(mazda_tools.reconcile())

        if path == '/api/claude-sdk-account':
            return self.json_response(frita.claude_sdk_account_payload())

        if path == '/api/claude-sdk-activity':
            # The panel polls this once a second. Folding the same payload
            # into the token-rate history here costs nothing and means an
            # open dashboard never misses a run between sampler ticks.
            payload = claude_sdk_activity.activity_payload()
            claude_sdk_token_rate.ingest_activity(payload)
            return self.json_response(payload)

        if path == '/api/claude-sdk-token-rate':
            return self.json_response(claude_sdk_token_rate.token_rate_payload())

        if path == '/api/codex-watchdog-status':
            return self.json_response(codex_watchdog_status.status_payload())

        if path == '/api/router-agent':
            from router.classify import build_router_strategy
            strategy = build_router_strategy()
            if not strategy.agent_id:
                return self.json_response({'ok': False, 'error': 'router agent not found'})
            return self.json_response({'ok': True, 'agent_id': strategy.agent_id})

        if path == '/api/receptionist-agent':
            receptionist = current_ports().agents.receptionist()
            if receptionist is None:
                return self.json_response({'ok': False, 'error': 'receptionist agent not found'})
            # Which brain answers Toyota's box: receptionist_team's sidecar
            # (LanceDB memory + finance_team delegation) when it's up, else
            # the Letta streaming CLI. See toyota_service.preferred_backend.
            conversation = toyota_service.preferred_backend()
            return self.json_response({
                'ok': True, 'agent_id': receptionist['agent_id'],
                'name': receptionist['name'],
                'voice_media_backend': voice_admission.VOICE_MEDIA.backend_for(
                    receptionist['agent_id']),
                'conversation_backend': conversation['backend'],
                'conversation_backend_forced': conversation['forced'],
                'conversation_service': conversation['service'],
            })

        if path == '/api/voice-media-backend':
            # Which transcriber an agent page's Start button should upload to.
            # Toyota learns hers from /api/receptionist-agent; Sydney, who
            # shares Toyota's voice pilot, asks here. See voice.media_admission.
            return self.json_response({
                'ok': True, 'agent_id': agent_id,
                'voice_media_backend': voice_admission.VOICE_MEDIA.backend_for(agent_id),
            })

        if path == '/api/agent-voice':
            return self.json_response(srv.agent_voice_payload(agent_id))

        if path == '/api/agent-context':
            return self.json_response(conversation_management.context_payload(agent_id))

        if path == '/api/agent-activity':
            return self.json_response(srv.agent_activity_status())

        if path == '/api/agent-health':
            return self.json_response(srv.agent_health_status())

        if path == '/api/vendor-keys':
            return self.json_response(srv.list_vendor_keys())

        if path == '/api/expense-categories':
            return self.json_response(current_ports().expense.categories())

        if path == '/api/rol-finance-categories':
            # Full {name, cls, bg, fg, excluded} rows, not just names -- the
            # report-page category picker (rol_finances'
            # restructure_verified_transactions.py) needs the styling fields
            # to paint its dropdown, and silently degraded to a frozen
            # 13-item fallback list for months because a name-only shape used
            # to be served here (found 2026-08-27). Every consumer that only
            # wants names (readCategoriesResponse) already maps `.name`
            # itself, so widening this doesn't cost the simpler callers
            # anything.
            return self.json_response(
                {'ok': True, 'categories': srv._rol_finance_categories()})

        if path == '/api/rol-finance-category-for-ids':
            # A report row stores a leaf category_id (e.g. 190), not one of the
            # ~24 reporting-bucket ids the dialog above lists -- so a report
            # generator baking initial row colors needs the bucket each id
            # totals under, not the bucket list itself. `ids` is a
            # comma-separated list; unknown/blank ids resolve to Uncategorized
            # rather than 404ing, since a report build should never fail
            # closed over one bad id.
            ids_param = query.get('ids', [''])[0]
            ids = [part for part in ids_param.split(',') if part != '']
            return self.json_response(
                {'ok': True, 'categories': srv._rol_finance_category_for_ids(ids)})

        if path == '/api/pending-vendor-review':
            return self.json_response(srv.list_pending_vendor_review())

        if path == '/api/model-stats-sources':
            return self.json_response([
                {'key': k, 'label': v.label, 'kind': v.kind}
                for k, v in MODEL_STAT_SOURCES.items()
            ])

        if path == '/api/model-stats':
            src = query.get('source', [''])[0]
            if src == 'agent-assignments':
                out = model_stats_assignments.assignments_status(srv.model_stats_agents_payload())
            else:
                out = model_stats_reader.model_stats(src)
            return self.json_response(model_stats_mute.apply_mute_overlay(out, src))

        if path == '/api/mazda-mode':
            return self.json_response(srv.mazda_mode_status())

        if path == '/api/codex-sync-status':
            return self.json_response(codex_sync_status.codex_sync_status().model_dump(mode='json'))

        if path == '/api/chatgpt-provider-account-status':
            return self.json_response(srv.get_chatgpt_provider_account_status().model_dump(mode='json'))

        if path == '/api/pc-monitors':
            return self.json_response([
                {'key': k, 'label': v.label, 'note': v.note}
                for k, v in PC_MONITORS.items()
            ])

        if path == '/api/wsl-interop':
            return self.json_response(wsl_interop_entry.wsl_interop_payload())

        if path == '/api/agent-bridge-poll':
            return self.json_response(agent_bridge_poll.agent_bridge_poll_payload())

        if path == '/api/printer':
            return self.json_response(printer_panel.printer_payload(query.get('refresh', [''])[0] == '1'))

        if path == '/api/adw-debugger/feed':
            return self.json_response(adw_debugger_feed.payload(query))

        if path == '/api/adw-debugger/run':
            return self.json_response(adw_debugger_feed.run_payload(query))

        if path == '/api/live-activity':
            return self.json_response(live_activity.payload(query))

        if path == '/api/agent-progress':
            return self.json_response(agent_progress_service.service().board())

        if path == '/api/agent-progress/console':
            return self.json_response(agent_progress_service.service().console(agent_id, query.get('after', [''])[0]))

        if path == '/api/agent-progress/assignments':
            return self.json_response(agent_progress_service.service().assignment_status())

        if path == '/api/worker-activity':
            return self.json_response(worker_activity.payload())
        if path == '/api/supervisor-health':
            return self.json_response(supervisor_health.payload())

        if path == '/api/remediation-models':
            # Same registry Worker Activity already renders as disabled buttons for
            # anything unconfigured (renderWorkerProviderSelection); the "Execute
            # agent" model selector reuses it rather than hand-coding which models
            # exist here too.
            return self.json_response(model_registry.provider_selection_payload(current='claude-sonnet'))

        if path == '/api/alert-remediation/status':
            # Progress of the one Bridge task "Execute agent" dispatched for this
            # alert; the Bridge client token stays server-side in remediation_runner.
            return self.json_response(remediation_dispatch.status(query.get('alert_key', [''])[0]))

        if path == '/api/pc-metrics':
            return self.json_response(pc_metrics.pc_metrics(query.get('pc', [''])[0]))

        if path == '/api/agent-card':
            agent = next((a for a in srv.build_agent_list()
                          if a['id'] == agent_id or a['name'] == agent_id), None)
            if not agent:
                return self.json_response({'error': 'agent not found'})
            return self.json_response(srv.build_agent_card(agent['name'], agent['id']))

        if path == '/api/thoughts':
            if agent_id == 'agent-claude':
                return self.json_response([])   # Claude Code doesn't have thoughts
            lid = srv.letta_id_for(agent_id)
            if lid:
                scanner_key = query.get('scanner', [''])[0]
                intake = srv.get_scanner_intake(scanner_key) if scanner_key else None
                conversation_id = str(
                    (intake or {}).get('conversation_id') or '').strip()
                return self.json_response(srv.cached_thoughts(lid, conversation_id))
            return self.json_response([])

        if path == '/api/messages':
            if agent_id == 'agent-claude':
                now = datetime.now(timezone.utc)
                rows = srv._load_json(srv.CLAUDE_LOG_FILE)
                rows = [r for r in rows if srv._within_max_age(r, now)]
                return self.json_response(rows)
            lid = srv.letta_id_for(agent_id)
            if lid:
                return self.json_response(srv.letta_convo(lid))
            return self.json_response([])

        if path == '/api/toolcalls':
            if agent_id == 'agent-claude':
                return self.json_response(srv._load_json(srv.CLAUDE_TOOL_LOG_FILE))
            lid = srv.letta_id_for(agent_id)
            if lid:
                return self.json_response(srv.letta_toolcalls(lid))
            return self.json_response([])

        if path == '/api/servers':
            return self.json_response([
                {
                    'key': s['key'],
                    'name': s['name'],
                    'note': s.get('note', ''),
                    'url': s.get('health_url'),
                    'health_url': s.get('health_url'),
                    'skills': s.get('skills', []),
                }
                for s in current_ports().servers.all()
            ])

        if path == '/api/server-logs':
            key = query.get('server', [''])[0]
            q = query.get('q', [''])[0]
            cfg = srv.get_server(key)
            if not cfg:
                return self.json_response({'status': {'ok': False, 'text': 'unknown server'}, 'rows': []})
            return self.json_response(srv.server_log_rows(cfg, q))

        if path == '/api/server-health':
            # Overall health: returns per-server status + aggregate status.
            # A server is "down" if it has a health_url and it doesn't respond OK.
            # A server is "starting" if marked as such by a recent start action.
            # Log-only servers (no health_url) have no endpoint to ping — their
            # status is derived from whether they're still writing to their log
            # (see log_activity_health): recent writes → up, stale/missing → down.
            result = {
                'servers': [],
                'all_up': True,
                'any_down': False,
                'any_concern': False,
                'any_stale': False,
            }
            status_by_key = {}
            container_states = [None]  # lazily probed once per build if needed
            restartable_keys = current_ports().servers.restartable_keys()
            for cfg in current_ports().servers.all():
                has_active_check = cfg.get('health_url') or cfg.get('tcp_check') or cfg.get('check')
                key = cfg['key']
                restartable = key in restartable_keys
                health = None
                if has_active_check:
                    health = srv.cached_server_health(cfg)
                elif cfg.get('log_file'):
                    health = log_files.log_activity_health(cfg)

                if health is not None and health.get('ok'):
                    # A real "up" always wins — flip out of the starting window.
                    server_lifecycle.clear_server_starting(key)
                # Same classifier the detail panel uses (server_status_kind) so the
                # tab and the opened page never disagree.
                status = srv.server_status_kind(cfg, health)
                if status is None:
                    continue
                status_by_key[key] = status

                # Root-cause grouping: if this server depends on a node that's not
                # healthy, mark it blocked_by so it reads as a symptom, not its own
                # failure (the node is restartable, so it reads 'concern' not 'down').
                dep = cfg.get('depends_on')
                blocked_by = dep if (dep and status_by_key.get(dep) not in (None, 'up')) else None

                down_for, stale = server_lifecycle.track_down_duration(key, status)
                _fc = failures.classify_failure((health or {}).get('text', '')) if status != 'up' else None
                entry = {
                    'key': key,
                    'name': cfg['name'],
                    'status': status,
                    'restartable': restartable,
                    'down_for_seconds': down_for,
                    'stale': stale,
                }
                if blocked_by:
                    entry['blocked_by'] = blocked_by
                if _fc:
                    entry['failure_class'] = _fc[0]
                # Indicator #2: attach the Docker container status (exit code /
                # restart count) for Win10-hosted servers when they're not up.
                if key in WIN10_CONTAINERS and status != 'up':
                    if container_states[0] is None:
                        container_states[0] = win10_node.win10_container_states()
                    cs = win10_node.container_status_for(key, container_states[0])
                    if cs:
                        entry['container_status'] = cs
                result['servers'].append(entry)
                if status == 'down':
                    result['any_down'] = True
                    result['all_up'] = False
                elif status in ('concern', 'starting'):
                    result['any_concern'] = True
                if stale:
                    result['any_stale'] = True
            return self.json_response(result)

        if path == '/api/rol-finance-reports':
            reports = current_ports().reports
            month_key = reports.resolve_month_key(query.get('month', [None])[0])
            base_dir = srv._rol_reports_base_dir(month_key)
            result = []
            for r in reports.cards_for_month(month_key):
                report_file = os.path.join(base_dir, r['dir'], 'report.html')
                exists = os.path.isfile(report_file)
                status = srv._classify_report_status(report_file) if exists else 'missing'
                entry = {
                    'key': r['key'],
                    'label': r['label'],
                    'exists': exists,
                    'status': status,
                    'url': f'{reports.url_prefix}/{month_key}/{r["dir"]}/report.html' if exists else None,
                }
                # Red and yellow reports carry the human-facing reason and
                # recommended action pulled from the report itself, since the
                # iframe hides everything but Verified Transactions.
                if status in ('fail', 'review'):
                    detail = srv._extract_report_attention_detail(report_file)
                    if not detail:
                        detail = {
                            'badge': 'REVIEW NEEDED' if status == 'review' else 'FAILED',
                            'summary': 'This report needs attention but does not include a structured explanation.',
                            'recommended_action': 'Open the full report, identify the unresolved verification item, and update or reprocess the document.',
                        }
                    entry['attention_detail'] = detail
                    if detail:
                        # Preserve the existing API field for older red-row
                        # clients while they migrate to attention_detail.
                        if status == 'fail':
                            entry['failure_detail'] = detail
                result.append(entry)
            # Synthetic "Receipt Only" tab: receipts with no bank-statement
            # transaction. Include the exact resolved-file count so completed
            # receipt work is visible in the month overview even while every
            # statement/document placeholder is still red.
            receipt_count = len(srv._fetch_receipt_only_rows(month_key))
            result.append({
                'key': 'receipt-only',
                'label': 'Receipt Only',
                'exists': True,
                'status': None,
                'receipt_count': receipt_count,
                'url': f'{srv.RECEIPT_ONLY_REPORT_PATH}?month={month_key}',
            })
            return self.json_response(result)

        if path == '/api/rol-finance-recent-reports':
            try:
                limit = int(query.get('limit', ['5'])[0])
            except (ValueError, TypeError):
                limit = 5
            return self.json_response(srv._rol_finance_recent_reports(limit))

        # Change-token for the Recent Report dialog's poll loop — bumps the
        # instant a scan is dispatched (record_recent_intake), independent of
        # the later Mazda STEP 8 stored-expense event.
        if path == '/api/intake-state':
            return self.json_response(
                {'token': current_ports().intake.intake_state_token()})

        if path == '/api/expense-stored-events':
            try:
                since_ts = float(query.get('since', ['0'])[0])
            except (ValueError, TypeError):
                since_ts = 0.0
            return self.json_response(srv.get_stored_expense_events(since_ts))

        # Fail-loud intake-halt state — IntakeHaltAlert polls this and raises a
        # full-screen "cannot continue" modal while a halt is active.
        if path == '/api/intake-halt':
            return self.json_response(srv.read_intake_halt())

        # Yes/No questions an agent_blocks ADW is waiting on -- AdwPromptDialog
        # polls the bare route; the asking ADW reads its answer back by ?id=.
        if path == '/api/adw-prompt':
            return self.json_response(
                adw_prompts.read_prompt(query.get('id', [''])[0]))

        # Statements quarantined in bank_statements/_needs_review/ — the Scanner
        # screen polls this and pops a dialog for each one.
        if path == '/api/statement-reviews':
            return self.json_response({
                'ok': True,
                'reviews': statement_review.list_reviews(),
            })

        if path == '/api/statement-review-document':
            fp = statement_review.review_document_path(
                query.get('id', [''])[0])
            if fp:
                ext = os.path.splitext(fp)[1].lower()
                ctype = {
                    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                    '.png': 'image/png', '.gif': 'image/gif',
                    '.webp': 'image/webp', '.pdf': 'application/pdf',
                }.get(ext, 'application/octet-stream')
                return self.serve_file(fp, ctype)
            self.send_error(404)
            return

        if path == '/api/eg-finance/months':
            try:
                return self.json_response(eg_books_service.months(query.get('org_id', [3])[0]))
            except Exception as e:
                return self.json_response({'years': [], 'error': str(e)})

        if path == '/api/eg-finance/categories':
            try:
                return self.json_response(eg_books_service.categories(query.get('org_id', [3])[0]))
            except Exception as e:
                return self.json_response({'categories': [], 'error': str(e)})

        if path == '/api/eg-finance/month':
            month = (query.get('month', [''])[0] or '').strip()
            try:
                return self.json_response(eg_books_service.month(month, query.get('org_id', [3])[0]))
            except Exception as e:
                return self.json_response({'expenses': [], 'transactions': [], 'error': str(e)})

        if path == '/api/rol-finance-recent-scans':
            try:
                limit = int(query.get('limit', ['5'])[0])
            except (TypeError, ValueError):
                limit = 5
            month = (query.get('month', [''])[0] or '').strip() or None
            try:
                return self.json_response(srv._fetch_recent_scans(limit, month))
            except Exception as e:
                return self.json_response(
                    {'rows': [], 'queue_total': 0, 'limit': 5, 'error': str(e)})

        if path == '/api/rol-finance-month-status':
            try:
                return self.json_response({'months': srv._fetch_month_status()})
            except Exception as e:
                return self.json_response({'months': [], 'error': str(e)})

        if path == '/api/ssh-connections':
            return self.json_response([
                {'key': c['key'], 'name': c['name'], 'note': c.get('note', ''),
                 'muted': ssh_connection_mute.is_muted(c['key'])}
                for c in SSH_CONNECTIONS
            ])

        if path == '/api/ssh-connection-health':
            # Overall SSH health: a real `ssh ... echo CONNECTED` round trip per
            # connection. "down" means SSH itself is broken to that host. A muted
            # connection's status is downgraded to 'up' here so its tab stops
            # blinking; the detail panel/logs below read the real status straight
            # from ssh_checks and are never overlaid.
            result = {'connections': [], 'all_up': True, 'any_down': False}
            for cfg in SSH_CONNECTIONS:
                snapshot = ssh_checks.cached_ssh_health_metadata(cfg)
                h = snapshot['result'] or ssh_checks.cached_ssh_health(cfg)
                status = snapshot['status'] if snapshot['result'] is not None else ('up' if h.get('ok') else 'down')
                entry = ssh_connection_mute.apply_mute_overlay(
                    {'key': cfg['key'], 'name': cfg['name'], 'status': status,
                     'last_checked': snapshot['checked_at'],
                     'detail': (h or {}).get('text', '')}, cfg['key'])
                result['connections'].append(entry)
                if entry['status'] == 'down':
                    result['any_down'] = True
                    result['all_up'] = False
            return self.json_response(result)

        if path == '/api/ssh-connection-logs':
            key = query.get('conn', [''])[0]
            cfg = ssh_checks.get_ssh_connection(key)
            if not cfg:
                return self.json_response({'status': {'ok': False, 'text': 'unknown connection'}, 'rows': []})
            return self.json_response({'status': ssh_checks.cached_ssh_health(cfg),
                                       'rows': ssh_checks.connection_log_rows(key)})

        if path == '/api/ssh-connection-test':
            key = query.get('conn', [''])[0]
            cfg = ssh_checks.get_ssh_connection(key)
            if not cfg:
                return self.json_response({'ok': False, 'text': 'unknown connection'})
            return self.json_response(ssh_checks.run_manual_test(cfg))

        if path == '/' or path == '':
            return self.serve_file(os.path.join(HERE, 'dashboard.html'), 'text/html')

        if path == srv.ROL_FINANCES_PLAN_PATH:
            return self.serve_file(srv.ROL_FINANCES_PLAN_FILE, 'text/html')

        if path == srv.RECEIPT_ONLY_REPORT_PATH:
            try:
                month_key = current_ports().reports.resolve_month_key(
                    query.get('month', [None])[0])
                body = srv.build_receipt_only_report_html(month_key)
            except Exception as e:
                from html import escape as _esc
                import traceback as tb
                body = ('<!doctype html><meta charset="utf-8"><body><pre>'
                        'DEBUG: Receipt Only endpoint is being executed\n'
                        + _esc(tb.format_exc()) + '</pre></body></html>')
            data = body.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path == current_ports().reports.recently_stored_path:
            try:
                body = current_ports().reports.recently_stored_html()
            except Exception as e:
                from html import escape as _esc
                body = ('<!doctype html><meta charset="utf-8"><body>'
                        '<pre>Recently Stored build error: %s</pre>' % _esc(safe_error(e)))
            data = body.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return

        if path == srv.RECENT_REPORT_PATH:
            try:
                body = srv.build_recent_report_html()
            except Exception as e:
                from html import escape as _esc
                body = ('<!doctype html><meta charset="utf-8"><body>'
                        '<pre>Recent Report build error: %s</pre>' % _esc(safe_error(e)))
            data = body.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            # Always re-resolved — a cached copy would pin an older document.
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return

        if path == '/add_expense.html':
            try:
                body = add_expense_page.build_add_expense_html()
            except Exception as e:
                from html import escape as _esc
                body = ('<!doctype html><meta charset="utf-8"><body>'
                        '<pre>Add Expense build error: %s</pre>' % _esc(safe_error(e)))
            data = body.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return

        if path == srv.SCANNER_REPORT_PATH:
            try:
                body = srv.build_scanner_report_html(query.get('scanner', [''])[0])
            except Exception as e:
                from html import escape as _esc
                body = ('<!doctype html><meta charset="utf-8"><body>'
                        '<pre>Scanner Report build error: %s</pre>' % _esc(safe_error(e)))
            data = body.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            # Always re-resolved — a cached copy would pin an older scan.
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return

        if path.startswith(current_ports().reports.url_prefix + '/'):
            fp = srv._report_file_for_url(path)
            if fp:
                verified_only = query.get('verified', ['0'])[0] == '1'
                data = srv._report_html_with_current_picker(
                    fp, verified_only=verified_only).encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)
            return

        if path == '/api/scanner-status':
            return self.json_response(
                current_ports().scanner.status(query.get('scanner', [''])[0]))

        if path == '/api/scanner-diagnostics':
            return self.json_response(
                current_ports().scanner.diagnostics(query.get('scanner', [''])[0]))

        if path == '/api/scanner-intake-status':
            key = query.get('scanner', [''])[0]
            intake = srv.get_scanner_intake(key)
            response = ScannerIntakeStatusResponse.from_intake(intake)
            return self.json_response(response.model_dump(exclude_none=True))

        if path == current_ports().scanner.image_url_prefix:
            fp = current_ports().scanner.image_path(query.get('scanner', [''])[0])
            if fp and os.path.isfile(fp):
                ctype = 'image/jpeg' if fp.endswith(('.jpg', '.jpeg')) else 'image/png'
                return self.serve_file(fp, ctype)
            self.send_error(404)
            return

        if path == srv.INTAKE_DOCUMENT_URL_PREFIX:
            fp = srv.scanner_intake_document_path(query.get('scanner', [''])[0])
            if fp:
                ext = os.path.splitext(fp)[1].lower()
                ctype = {
                    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                    '.png': 'image/png', '.webp': 'image/webp',
                }.get(ext, 'application/octet-stream')
                return self.serve_file(fp, ctype)
            self.send_error(404)
            return

        for _prefix, _serve_base, _subtree in srv.RECEIPT_MOUNTS:
            if path.startswith(_prefix + '/'):
                rel = unquote(path[len(_prefix) + 1:])
                base = os.path.abspath(_serve_base)
                fp = os.path.abspath(os.path.join(base, rel))
                if os.path.commonpath([fp, base]) == base and os.path.isfile(fp):
                    ext = fp.rsplit('.', 1)[-1].lower()
                    ctype = {
                        'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
                        'gif': 'image/gif', 'webp': 'image/webp', 'pdf': 'application/pdf',
                    }.get(ext, 'application/octet-stream')
                    return self.serve_file(fp, ctype)
                self.send_error(404)
                return

        if path == '/report-source-document':
            try:
                document_path = srv._report_source_document_view(
                    query.get('report_path', [''])[0])
            except Exception as exc:
                print(f'[report-source-document] Render failed: {exc}')
                self.send_error(500, 'Could not render source document')
                return
            if document_path:
                ext = os.path.splitext(document_path)[1].lower()
                ctype = {
                    '.html': 'text/html; charset=utf-8',
                    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
                    '.png': 'image/png', '.gif': 'image/gif',
                    '.webp': 'image/webp', '.pdf': 'application/pdf',
                }.get(ext, 'application/octet-stream')
                return self.serve_file(document_path, ctype)
            self.send_error(404)
            return

        if path.startswith(srv.SUPPORTING_DOCUMENT_URL_PREFIX + '/'):
            parts = path[len(srv.SUPPORTING_DOCUMENT_URL_PREFIX) + 1:].split('/')
            document_path = (
                srv._supporting_document_view_for_expense(
                    parts[0],
                    parts[1],
                    # raw — see /api/supporting-documents
                    query.get('report_path', [''])[0],
                )
                if len(parts) == 2
                else None
            )
            if document_path:
                ext = os.path.splitext(document_path)[1].lower()
                if ext in {'.xlsx', '.xlsm'}:
                    browser_path = os.path.join(
                        srv.SUPPORTING_DOCUMENT_ANNOTATION_CACHE,
                        os.path.basename(document_path) + '.html',
                    )
                    try:
                        document_path = document_annotation.render_excel_for_browser(
                            document_path, browser_path)
                        ext = '.html'
                    except Exception as exc:
                        print(f'[supporting-document] Excel render failed: {exc}')
                        self.send_error(500, 'Could not render spreadsheet')
                        return
                ctype = {
                    '.html': 'text/html; charset=utf-8',
                    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
                    '.gif': 'image/gif', '.webp': 'image/webp',
                    '.pdf': 'application/pdf',
                    '.xlsx': (
                        'application/vnd.openxmlformats-officedocument.'
                        'spreadsheetml.sheet'
                    ),
                    '.xlsm': 'application/vnd.ms-excel.sheet.macroEnabled.12',
                }.get(ext, 'application/octet-stream')
                return self.serve_file(document_path, ctype)
            self.send_error(404)
            return

        # ADW-generated pages: one directory, contained like the static
        # fallthrough below, never cached so a new run shows on the next open.
        if path == ADW_GENERATED_URL_PREFIX or path.startswith(ADW_GENERATED_URL_PREFIX + '/'):
            rel = path[len(ADW_GENERATED_URL_PREFIX):].lstrip('/') or 'index.html'
            asset = resolve_static_asset(rel, (ADW_GENERATED_DIR,))
            if asset:
                with open(asset, 'rb') as f:
                    data = f.read()
            elif rel == 'index.html':
                data = (b'<!doctype html><meta charset="utf-8"><body style="font-family:'
                        b'system-ui,sans-serif;padding:24px"><h1>ADW Generated</h1>'
                        b'<p>No ADW-generated reports yet.</p></body>')
            else:
                self.send_error(404)
                return
            ctype = ('text/html; charset=utf-8'
                     if rel.lower().endswith(('.html', '.htm'))
                     else 'application/octet-stream')
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
            return

        if path.startswith('/'):
            asset = resolve_static_asset(path, (HERE, REPO_ROOT))
            if asset:
                return self.serve_file(asset)

        self.send_error(404)
