from .entities.partition import PartitionArmingStatusSelect
from .entities.link_suspend import LinkSuspendDurationSelect
from .runtime_data import InimPrimeConfigEntry


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities):
    partitions_coordinator = entry.runtime_data.coordinators.partitions

    entities = []

    if partitions_coordinator is not None:
        for partition in partitions_coordinator.gateway.partitions.values():
            entities.append(PartitionArmingStatusSelect(partitions_coordinator, partition))

    if entry.runtime_data.gateway.supports_link_suspend:
        entities.append(LinkSuspendDurationSelect(entry.runtime_data.gateway, entry.data["serial_number"]))

    async_add_entities(entities)  # coordinators already refreshed before setup
