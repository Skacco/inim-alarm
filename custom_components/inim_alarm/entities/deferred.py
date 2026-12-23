"""Entities of data read after setup (timers, line resistances)."""
from homeassistant.core import callback


def add_when_read(entry, coordinator, build, async_add_entities) -> None:
    """Add the entities built by build() after the coordinator's first good
    read; stop listening then (also when there is nothing to add). build()
    returns None when its data has not been read yet: tried again later."""
    unsubscribe = None

    def remove() -> None:
        nonlocal unsubscribe
        if unsubscribe is not None:
            unsubscribe()
            unsubscribe = None

    @callback
    def _check() -> None:
        if unsubscribe is None or not coordinator.last_update_success or coordinator.data is None:
            return
        entities = build()
        if entities is None:
            return
        remove()
        if entities:
            async_add_entities(entities)

    unsubscribe = coordinator.async_add_listener(_check)
    entry.async_on_unload(remove)
    _check()
