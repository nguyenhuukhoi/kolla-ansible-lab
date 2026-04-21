# Multinode Interface Cases

This guide focuses only on interface-related Kolla Ansible multinode patterns.

It explains:

- which interface variables exist
- which ones inherit defaults
- when `globals.yml` is enough
- when to use `group_vars`
- when to use `host_vars`

## Core Rule

If an interface variable must be different between hosts or groups, do not set
that variable in `/etc/kolla/globals.yml`.

Keep:

- cluster-wide interface settings in `globals.yml`
- per-group interface settings in `group_vars`
- per-host exceptions in `host_vars`

Recommended inventory layout:

```text
/home/ubuntu/
  multinode
  group_vars/
  host_vars/
```

## Important Interface Variables

The main interface-related variables are:

- `network_interface`
- `api_interface`
- `kolla_external_vip_interface`
- `tunnel_interface`
- `neutron_external_interface`
- `neutron_bridge_name`
- `neutron_physical_networks`
- `dns_interface`
- `octavia_network_interface`
- `swift_storage_interface`
- `swift_replication_interface`

## Default Inheritance

Kolla provides these common defaults:

```yaml
network_interface: "eth0"
#kolla_external_vip_interface: "{{ network_interface }}"
#api_interface: "{{ network_interface }}"
#swift_storage_interface: "{{ network_interface }}"
#swift_replication_interface: "{{ swift_storage_interface }}"
#tunnel_interface: "{{ network_interface }}"
#dns_interface: "{{ network_interface }}"
#octavia_network_interface: "{{ api_interface }}"
#neutron_external_interface: "eth1"
```

Meaning:

- `network_interface` is the base default
- `api_interface` defaults to `network_interface`
- `kolla_external_vip_interface` defaults to `network_interface`
- `tunnel_interface` defaults to `network_interface`
- `dns_interface` defaults to `network_interface`
- `swift_storage_interface` defaults to `network_interface`
- `swift_replication_interface` defaults to `swift_storage_interface`
- `octavia_network_interface` defaults to `api_interface`
- `neutron_external_interface` defaults to `eth1`

Important:

- `neutron_external_interface` does not inherit from `network_interface`
- `neutron_bridge_name` defaults to `br-ex`
- `neutron_physical_networks` defaults to `physnet1`

## Case 1: Only `network_interface` Differs

Use this when a group only needs a different main interface and the default
inheritance is fine for API and tunnel traffic.

`multinode`

```ini
[control]
ctrl01
ctrl02

[compute]
az1_comp01
az1_comp02
az2_comp01
az2_comp02

[compute_az1]
az1_comp01
az1_comp02

[compute_az2]
az2_comp01
az2_comp02
```

`group_vars/control.yml`

```yaml
network_interface: "bond0.1208"
```

`group_vars/compute_az1.yml`

```yaml
network_interface: "bond0.1208"
```

`group_vars/compute_az2.yml`

```yaml
network_interface: "eno12399.1208"
```

Result:

- `api_interface` follows `network_interface`
- `tunnel_interface` follows `network_interface`
- `dns_interface` follows `network_interface`

## Case 2: Only `neutron_external_interface` Differs

Use this when:

- management/API/tunnel traffic can follow `network_interface`
- but provider or external traffic uses a different NIC per group

`multinode`

```ini
[compute]
az1_comp01
az1_comp02
az2_comp01
az2_comp02

[compute_az1]
az1_comp01
az1_comp02

[compute_az2]
az2_comp01
az2_comp02
```

`group_vars/compute_az1.yml`

```yaml
network_interface: "bond0.1208"
neutron_external_interface: "bond0.1400"
```

`group_vars/compute_az2.yml`

```yaml
network_interface: "eno12399.1208"
neutron_external_interface: "ens7"
```

This is a common provider-network layout.

## Case 3: `api_interface`, `tunnel_interface`, and `neutron_external_interface` Differ

Use this when one group uses different interfaces for:

- management/API traffic
- overlay/tunnel traffic
- provider/external traffic

`group_vars/compute_az1.yml`

```yaml
network_interface: "bond0.1208"
api_interface: "bond0.1208"
tunnel_interface: "bond0.1300"
neutron_external_interface: "bond0.1400"
```

`group_vars/compute_az2.yml`

```yaml
network_interface: "eno12399.1208"
api_interface: "eno12399.1208"
tunnel_interface: "ens6"
neutron_external_interface: "ens7"
```

Use this when default inheritance is not enough.

## Case 4: Control Nodes Also Differ

If control nodes do not all use the same interface layout, split them by group.

`multinode`

```ini
[control]
ctrl01
ctrl02
ctrl03

[control_bond]
ctrl01
ctrl02

[control_eth]
ctrl03
```

`group_vars/control_bond.yml`

```yaml
network_interface: "bond0.1208"
api_interface: "bond0.1208"
```

`group_vars/control_eth.yml`

```yaml
network_interface: "ens18"
api_interface: "ens18"
```

The same grouping pattern works for `network` and `compute` nodes.

## Case 5: Provider Network Uses Defaults

If all relevant hosts use:

- one external interface
- bridge `br-ex`
- physical network `physnet1`

then you may only need:

```yaml
neutron_external_interface: "eth1"
```

because Kolla defaults are:

```yaml
neutron_bridge_name: "br-ex"
neutron_physical_networks: "physnet1"
```

This is suitable only for the simple single-provider-network case.

## Case 6: Provider Network Needs Custom Bridge or Physnet

If different groups connect to different provider networks, set the mapping
explicitly.

`group_vars/network.yml`

```yaml
neutron_external_interface: "bond0.1400"
neutron_bridge_name: "br-ex1"
neutron_physical_networks: "physnet1"
```

`group_vars/compute_az2.yml`

```yaml
neutron_external_interface: "ens7"
neutron_bridge_name: "br-ex2"
neutron_physical_networks: "physnet2"
```

Use this when:

- hosts do not all see the same physnet
- different groups use different provider VLANs
- multiple external interfaces are used

## Case 7: One Host Is Special

When only one host is different, keep the group defaults in `group_vars` and
override the exception in `host_vars`.

`group_vars/compute_az2.yml`

```yaml
network_interface: "eno12399.1208"
api_interface: "eno12399.1208"
tunnel_interface: "ens6"
neutron_external_interface: "ens7"
```

`host_vars/az2_comp02.yml`

```yaml
neutron_external_interface: "ens8"
```

This is cleaner than creating a new group for one host.

## Service-Specific Interface Variables

Only set these if you enable the corresponding service:

- `dns_interface`: Designate MDNS
- `octavia_network_interface`: Octavia management network
- `swift_storage_interface`: Swift storage traffic
- `swift_replication_interface`: Swift replication traffic

If these services are not enabled, you usually do not need to customize these
variables.

## What To Keep Out of `globals.yml`

If hosts differ, avoid setting these in `/etc/kolla/globals.yml`:

```yaml
network_interface:
api_interface:
kolla_external_vip_interface:
tunnel_interface:
swift_storage_interface:
swift_replication_interface:
dns_interface:
octavia_network_interface:
neutron_external_interface:
neutron_bridge_name:
neutron_physical_networks:
```

Only keep them in `globals.yml` when they really are the same everywhere they
apply.

## Simple Decision Order

1. If all hosts are the same, use `globals.yml`.
2. If a whole group is the same, use `group_vars`.
3. If one host is different, use `host_vars`.
4. If only `network_interface` differs, set only that first.
5. If API, tunnel, or provider traffic differ, set them explicitly.

## Validation

Before deployment:

```bash
kolla-ansible -i /home/ubuntu/multinode prechecks
```

Check resolved interface variables:

```bash
ansible -i /home/ubuntu/multinode az1_comp01 -m debug -a 'var=network_interface'
ansible -i /home/ubuntu/multinode az1_comp01 -m debug -a 'var=api_interface'
ansible -i /home/ubuntu/multinode az1_comp01 -m debug -a 'var=tunnel_interface'
ansible -i /home/ubuntu/multinode az1_comp01 -m debug -a 'var=neutron_external_interface'
```

For provider networks, also verify after deployment:

- the expected bridge exists
- MTU matches end-to-end
- provider-network instances work on every compute node

## References

- Multinode docs: https://docs.openstack.org/kolla-ansible/latest/user/multinode.html
- Neutron docs: https://docs.openstack.org/kolla-ansible/latest/reference/networking/neutron.html
- Octavia docs: https://docs.openstack.org/kolla-ansible/latest/reference/networking/octavia.html
- Designate docs: https://docs.openstack.org/kolla-ansible/latest/reference/networking/designate-guide.html
- Swift docs: https://docs.openstack.org/kolla-ansible/2023.2/reference/storage/swift-guide.html
