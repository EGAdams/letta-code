"""Failure alerts from every receptionist who sends work through the post office.

A task Toyota or Sydney sent to another agent that failed raises an alert on
her sidecar (agent_blocks' agent_comms/alerts.py). This gathers them for the
dashboard's ReceptionistFailureAlert, which shows, speaks and notifies each
one on whatever tab is open, and passes "Got it" back to the sidecar that
raised it.

Programmed against IAlertSource only: each profile module's BRIDGE, plus
the Star Trek Bridge gateway's own queue watch (gateway_alerts), which raises
its alerts from off this machine and so still has them after an outage, the
factory watchdog (factory_alerts), which watches the workers and both
supervisors on this machine and is itself watched by its heartbeat, and the
independent ADW task supervisor's own per-task problems (adw_task_alerts),
which were previously visible only on the Worker Activity page's table.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

import sydney_service
import cashy_service
import yolanda_service
import liz_service
import toyota_service
import gateway_alerts
import factory_alerts
import adw_task_alerts
import remediation_dispatch
from alert_text import alert_text, where_to_read
from receptionist_sidecar import ReceptionistAlertAckRequest


log = logging.getLogger(__name__)
HOLDS_BROKEN = 'The record of earlier repairs could not be checked, so no agent is offered. Its owner has to look.'


class IAlertSource(Protocol):
    """The part of a sidecar this module uses; SidecarBridge and GatewayAlertSource both satisfy it."""

    name: str

    def alerts(self) -> dict[str, Any]: ...

    def acknowledge_alerts(self, ids: list[str] | None) -> dict[str, Any]: ...


class IRepairHolds(Protocol):
    """Which alerts must not be handed to a coding agent, and why."""

    def holds(self, texts: dict[str, str], request_ids: dict[str, str] | None = None) -> dict[str, str]: ...

    def cleared(self, alert_keys: list[str]) -> None:
        """These alerts are known to be over, so what comes later under the same key is a new problem."""


def sources() -> dict[str, IAlertSource]:
    # A function, not a constant, so a test's rebind of BRIDGE is seen.
    return {'toyota': toyota_service.BRIDGE, 'sydney': sydney_service.BRIDGE,
            'cashy': cashy_service.BRIDGE, 'yolanda': yolanda_service.BRIDGE,
            'liz': liz_service.BRIDGE, 'bridge': gateway_alerts.from_environment(),
            'factory': factory_alerts.from_environment(),
            'adw_tasks': adw_task_alerts.from_environment()}


#: The repair agent has no Bridge access, so a Bridge record is never its to fix.
OWNER_ONLY = "The repair agent cannot read the Bridge, so this is for the request's owner."


def collect(bridges: dict[str, IAlertSource] | None = None, repairs: IRepairHolds | None = None) -> dict[str, Any]:
    """Every pending alert, each tagged with whose it is. Never raises.

    A sidecar that is down is left to Server Management; one that is up but
    cannot read its alerts is reported, because that is a silent failure too.
    One that a coding agent must not be sent to says why in ``needs_owner``.
    """
    if bridges is None and repairs is None:
        repairs = remediation_dispatch.from_environment()
    alerts, errors, readable = [], [], []
    for agent, bridge in (bridges or sources()).items():
        state = bridge.alerts()
        for alert in state.get('alerts') or []:
            if isinstance(alert, dict) and alert.get('id'):
                alerts.append({**_guarded(alert), 'agent': agent, 'name': bridge.name})
        if state.get('ok'):
            readable.append(f'{agent}:unreadable')
        if not state.get('ok') and state.get('reachable', True):
            errors.append({'agent': agent, 'name': bridge.name, 'error': state.get('error', 'unknown error')})
    if repairs is not None:
        try:
            repairs.cleared(readable)
            _mark_holds(alerts, errors, repairs)
        except Exception:  # noqa: BLE001 -- an alert is never lost because the repair record is broken
            log.exception('could not check which alerts may be repaired')
            for item in [*alerts, *errors]:
                item['needs_owner'] = HOLDS_BROKEN
    for alert in alerts:
        if alert['agent'] == 'bridge' and alert.get('outcome') != 'succeeded':
            alert.setdefault('needs_owner', OWNER_ONLY)
    return {'ok': True, 'alerts': alerts, 'errors': errors}


def _guarded(alert: dict) -> dict:
    """A receptionist's own alert quotes the error of whoever she asked (``recipient``). The other sources
    have already decided what their cards may say."""
    if 'recipient' not in alert:
        return alert
    text, prompt_text = alert_text([alert['recipient']], alert.get('diagnostics') or alert.get('error'),
                                   where_to_read(alert.get('task_id')))
    return {**alert, 'diagnostics': text, 'error': text, 'prompt_text': prompt_text}


def _mark_holds(alerts: list[dict], errors: list[dict], repairs: IRepairHolds) -> None:
    # The same keys receptionist-failure-alert.js gives its cards.
    keyed = [(f"task:{a['task_id']}" if a.get('task_id') else f"{a['agent']}:{a['id']}",
              str(a.get('diagnostics') or a.get('spoken') or ''), a)
             for a in alerts if a.get('kind') != 'task_completed' and a.get('outcome') != 'succeeded']
    keyed += [(f"{e['agent']}:unreadable", str(e['error']), e) for e in errors]
    reasons = repairs.holds({key: text for key, text, _ in keyed},
                            {key: str(item['request_id']) for key, _, item in keyed if item.get('request_id')})
    for key, _, item in keyed:
        if key in reasons:
            item['needs_owner'] = reasons[key]


def acknowledge(request: ReceptionistAlertAckRequest,
                bridges: dict[str, IAlertSource] | None = None) -> dict[str, Any]:
    return (bridges or sources())[request.agent].acknowledge_alerts(request.ids)
