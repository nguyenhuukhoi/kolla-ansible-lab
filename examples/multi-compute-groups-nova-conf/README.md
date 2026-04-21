# Multiple Compute Groups With Different `nova.conf`

This example shows a practical way to handle multiple compute groups with
different Nova configuration.

Kolla Ansible supports these `nova.conf` override paths:

- `/etc/kolla/config/nova.conf`
- `/etc/kolla/config/nova/nova-compute.conf`
- `/etc/kolla/config/nova/<hostname>/nova.conf`

It does **not** natively support a group-level file such as:

- `/etc/kolla/config/nova/compute_hdd/nova.conf`

Because of that, the safe pattern is:

1. Keep one source file per logical compute group.
2. Generate host-specific files into `/etc/kolla/config/nova/<hostname>/nova.conf`.

Example inventory:

```ini
[compute]
compute01
compute02
compute03
compute04

[compute_hdd]
compute01
compute02

[compute_ssd]
compute03
compute04
```

Example source files:

- `examples/multi-compute-groups-nova-conf/group-configs/compute_hdd.nova.conf`
- `examples/multi-compute-groups-nova-conf/group-configs/compute_ssd.nova.conf`

Generate the host-specific files with:

```bash
bash examples/multi-compute-groups-nova-conf/render-host-nova-configs.sh
```

That script creates:

- `examples/multi-compute-groups-nova-conf/output/compute01/nova.conf`
- `examples/multi-compute-groups-nova-conf/output/compute02/nova.conf`
- `examples/multi-compute-groups-nova-conf/output/compute03/nova.conf`
- `examples/multi-compute-groups-nova-conf/output/compute04/nova.conf`

Copy them to the real Kolla config path like this:

```text
/etc/kolla/config/nova/compute01/nova.conf
/etc/kolla/config/nova/compute02/nova.conf
/etc/kolla/config/nova/compute03/nova.conf
/etc/kolla/config/nova/compute04/nova.conf
```

If the difference can be expressed as normal inventory variables, prefer
`group_vars` first. Use host-specific `nova.conf` files only when you need
raw INI overrides.
