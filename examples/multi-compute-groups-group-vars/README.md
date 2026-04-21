# Multiple Compute Groups Using `group_vars`

This example shows the cleaner approach for multiple compute groups when the
difference can be expressed through Ansible variables instead of raw INI
overrides.

There are two different patterns here, and it is important to separate them:

1. Variables that Kolla already consumes directly in templates or tasks.
2. Variables that Nova understands, but Kolla does not render by default.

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

Inventory directory layout:

```text
/home/ubuntu/
  multinode
  group_vars/
    compute_hdd.yml
    compute_ssd.yml
```

Example `group_vars/compute_hdd.yml`:

```yaml
nova_cell_compute_provider_config:
  meta:
    schema_version: "1.0"
  providers:
    - identification:
        name: "$COMPUTE_NODE"
      inventories:
        additional:
          - CUSTOM_DISK_HDD:
              total: 12
              reserved: 0
              min_unit: 1
              max_unit: 1
              step_size: 1
              allocation_ratio: 1.0
```

Example `group_vars/compute_ssd.yml`:

```yaml
nova_cell_compute_provider_config:
  meta:
    schema_version: "1.0"
  providers:
    - identification:
        name: "$COMPUTE_NODE"
      inventories:
        additional:
          - CUSTOM_DISK_SSD:
              total: 8
              reserved: 0
              min_unit: 1
              max_unit: 1
              step_size: 1
              allocation_ratio: 1.0
```

This works well because Kolla Ansible documents `nova_cell_compute_provider_config`
as a config-file-driven Nova Compute feature that may be set through inventory
group or host vars.

## Pattern 1: Supported Kolla Variable

The files in `group_vars/` in this example use:

```yaml
nova_cell_compute_provider_config:
```

This is a good example of a variable that Kolla supports directly, so setting
it in `group_vars` is enough.

## Pattern 2: Nova Option Not Rendered By Default

Some Nova options are not present in Kolla's default `nova.conf.j2` template.
For those, `group_vars` alone is not enough.

For example, these values:

```yaml
cpu_allocation_ratio: 8.0
ram_allocation_ratio: 1.5
```

will not automatically appear in `nova.conf` just because they exist in
`group_vars`.

For this case, use:

1. `group_vars` to define the values per compute group.
2. A Jinja-based config override file in `/etc/kolla/config/nova/nova.conf`.

Example inventory vars:

`group_vars/compute_hdd.yml`

```yaml
cpu_allocation_ratio: 8.0
ram_allocation_ratio: 1.5
```

`group_vars/compute_ssd.yml`

```yaml
cpu_allocation_ratio: 16.0
ram_allocation_ratio: 2.0
```

Example override file:

`/etc/kolla/config/nova/nova.conf`

```ini
[DEFAULT]
cpu_allocation_ratio = {{ cpu_allocation_ratio }}
ram_allocation_ratio = {{ ram_allocation_ratio }}
```

With that pattern:

- `compute01` and `compute02` get the HDD values
- `compute03` and `compute04` get the SSD values

This works because Kolla supports Jinja in config overrides, and the variables
are resolved from inventory for each host.

If you do not want to use a shared Jinja override file, the fallback is to use
host-specific files such as:

```text
/etc/kolla/config/nova/compute01/nova.conf
/etc/kolla/config/nova/compute02/nova.conf
```

Use this approach when:

- the setting already exists as a supported Kolla/Nova variable
- you want per-group behaviour without generating host-specific `nova.conf`

Use host-specific `nova.conf` files only when the setting cannot be expressed
cleanly via inventory variables.

Reference:

- https://docs.openstack.org/kolla-ansible/2025.2/reference/compute/nova-guide.html
- https://static.opendev.org/docs/kolla-ansible/2025.1/admin/advanced-configuration.html
- https://opendev.org/openstack/kolla-ansible/src/branch/stable/2025.1/ansible/roles/nova/templates/nova.conf.j2
