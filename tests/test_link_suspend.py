"""Connection suspended on the user's request (e.g. while Prime/STUDIO
programs the panel): closed, requests and commands refused, the cycle
pause does not reopen it, and it reopens on resume or by itself."""
import asyncio

import pytest

from custom_components.inim_alarm.adapters import primelan_adapter as pa
from custom_components.inim_alarm.const import LINK_SUSPENDED_MESSAGE
from custom_components.inim_alarm.gateway import InimPrimeGateway
from tests.test_cycle_pause import _PrimelanClient, _adapter


async def test_native_suspend_closes_refuses_and_reopens():
    adapter, client = _adapter()
    await adapter.suspend()
    assert client.disconnects == 1 and adapter.suspended

    async def _read():
        raise AssertionError("nothing may be sent while suspended")

    with pytest.raises(ConnectionError, match = LINK_SUSPENDED_MESSAGE):
        await adapter._call_with_reconnect(_read)
    with pytest.raises(ConnectionError, match = LINK_SUSPENDED_MESSAGE):
        await adapter._call_command(_read, ("output", 1, True))

    # the cycle pause ending meanwhile must not reopen it
    assert await adapter.resume()
    assert client.connects == 0 and adapter.suspended

    assert await adapter.unsuspend()
    assert client.connects == 1 and not adapter.suspended and not adapter.paused

    async def _ok():
        return "data"
    assert await adapter._call_with_reconnect(_ok) == "data"


async def test_primelan_suspend_closes_refuses_and_reopens():
    client = _PrimelanClient()
    adapter = pa.PrimelanAdapter(client)
    await adapter.suspend()
    assert client.closes == 1 and adapter.suspended
    with pytest.raises(ConnectionError, match = LINK_SUSPENDED_MESSAGE):
        await client._request("get_zones_status")
    assert await adapter.resume() and client.connects == 0
    assert await adapter.unsuspend()
    assert client.connects == 1
    await client._request("get_zones_status")
    assert client.requests == ["ping", "get_zones_status"]


async def test_gateway_suspends_both_and_resumes_by_itself():
    adapter, client = _adapter()
    primelan_client = _PrimelanClient()
    gateway = InimPrimeGateway(native = adapter, primelan = pa.PrimelanAdapter(primelan_client))
    changes = []
    gateway.add_suspend_listener(lambda: changes.append(gateway.link_suspended))
    await gateway.suspend_link(0.05)
    assert gateway.link_suspended and adapter.suspended and primelan_client.closes == 1
    await asyncio.sleep(0.15)
    assert not gateway.link_suspended and not adapter.suspended
    assert client.connects == 1 and primelan_client.connects == 1
    assert changes == [True, False]


async def test_switch_uses_the_duration_set():
    from custom_components.inim_alarm.entities.link_suspend import LinkSuspendDurationSelect, LinkSuspendSwitch

    adapter, _ = _adapter()
    gateway = InimPrimeGateway(native = adapter)
    number = LinkSuspendDurationSelect(gateway, "SN1")
    switch = LinkSuspendSwitch(gateway, "SN1")
    number.async_write_ha_state = lambda: None
    switch.async_write_ha_state = lambda: None
    assert number.current_option == "1 ora"
    await number.async_select_option("15 minuti")
    assert number.current_option == "15 minuti"
    await switch.async_turn_on()
    import time
    assert gateway.link_suspended_until == pytest.approx(time.time() + 15 * 60, abs = 2)
    assert switch.is_on and switch.extra_state_attributes["durata_minuti"] == 15
    await switch.async_turn_off()
    assert not switch.is_on


async def test_smartliving_suspend_closes_and_refuses_to_reconnect():
    from custom_components.inim_alarm.adapters.smartliving_adapter import SmartLivingAdapter

    class _Protocol:
        def __init__(self):
            self._lock = asyncio.Lock()
            self.connects = 0

        async def connect(self):
            self.connects += 1

    class _Client:
        def __init__(self):
            self._protocol = _Protocol()
            self.closes = 0

        async def close(self):
            self.closes += 1

    client = _Client()
    adapter = SmartLivingAdapter(client, "1234")
    await adapter.suspend()
    assert adapter.suspended and client.closes == 1
    with pytest.raises(Exception, match = LINK_SUSPENDED_MESSAGE):
        await client._protocol.connect()

    async def _cmd():
        raise AssertionError("not sent")
    with pytest.raises(ConnectionError, match = LINK_SUSPENDED_MESSAGE):
        await adapter._command(_cmd())
    assert await adapter.unsuspend()
    await client._protocol.connect()
    assert client._protocol.connects == 1
