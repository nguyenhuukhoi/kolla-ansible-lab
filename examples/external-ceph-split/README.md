# External Ceph Split Example

This example shows how to split Nova compute hosts across two external Ceph
clusters with Kolla Ansible:

- `compute01` to `compute05` use `ceph1`
- `compute06` to `compute10` use `ceph2`

Use the sample inventory in `examples/external-ceph-split/multinode` as a model.

For Nova on `2025.1`, shared files per Ceph cluster are enough:

- `/etc/kolla/config/nova/ceph1.conf`
- `/etc/kolla/config/nova/ceph1.client.nova.keyring`
- `/etc/kolla/config/nova/ceph2.conf`
- `/etc/kolla/config/nova/ceph2.client.nova.keyring`

Kolla first checks a host-specific path, then falls back to the shared
cluster-level path:

- `/etc/kolla/config/nova/<hostname>/<cluster>.conf`
- `/etc/kolla/config/nova/<cluster>.conf`

and for keyrings:

- `/etc/kolla/config/nova/<hostname>/<cluster>.client.nova.keyring`
- `/etc/kolla/config/nova/<cluster>.client.nova.keyring`

Required global setting:

```yaml
nova_backend_ceph: "yes"
```
