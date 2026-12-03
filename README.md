# CADO with the NFR-SHIELD compliance module

This repository holds the ontology of [NFR-SHIELD](https://github.com/NFR-SHIELD-FRAMEWORK),
which enforces an architect's non-functional requirements on Kubernetes through Kyverno
policies. It is a fork of [CADO](https://github.com/Efficient-Computing-Lab/CADO), the
Containerized Application Deployment Ontology, and adds a compliance module to it.

The architect describes the architecture as CADO individuals and states on them which
compliance standards each part must meet: CIS, NSA/CISA, Pod Security Standards, SOC 2 and
others, and a standard of the company's own. The NFR-SHIELD Engine reads these requirements,
selects the matching policies from the company's policy repository, and restricts them to the
Kubernetes objects that implement each element.

The compliance module stays at the level of standards. It does not model policies: a policy
names its standards in its `policies.kyverno.io/standards` annotation, using the keys that the
module's classes carry.

## Contents

| File | What it is |
|---|---|
| `ontology_files/tbox/entity.ttl` | CADO 2.0: the structure of a deployment (platforms, deployment units, namespaces, services, images, hosts, storage, secrets) |
| `ontology_files/tbox/compliance.ttl` | Compliance 1.0: one class per standard and per minimum severity, and the property that attaches a requirement to an element. Schema only, no individuals |
| `ontology_files/tbox/shapes.ttl` | SHACL shapes that check an architect's A-Box before the reasoner runs |
| `ontology_files/abox/instances_microservice.ttl` | Example: a three-tier "shop" on Docker Compose and Kubernetes, with compliance requirements |
| `ontology_files/abox/instances.ttl` | Example: WordPress and MySQL, without requirements |
| `ontology_files/*/catalog-v001.xml` | Map the ontology IRIs to the local files, for Protégé and ROBOT |
| `queries/`, `scripts/`, `tests/`, `docker-compose.yml` | Debugging tools for the ontology (see [Debugging tools](#debugging-tools)) |
| `docs/` | Documentation in Greek (see [docs/README.md](docs/README.md)) |

The NFR-SHIELD Engine and its CI use only the files in `ontology_files/tbox/`. The user loads
them into the knowledge base (RDF4J) with `nfr-shield tbox store`.

## Declaring requirements

A requirement is an individual typed with exactly one standard class and, optionally, one
minimum severity class. It is attached to a deployment unit, or to the namespace or service
that groups units, with `cmp:hasComplianceRequirement`. From the shop example:

```turtle
cado:Shop_Namespace cmp:hasComplianceRequirement [ rdf:type cmp:nsa_cisa , cmp:min_severity_high ] .
cado:Api_Service    cmp:hasComplianceRequirement [ rdf:type cmp:soc2 , cmp:min_severity_medium ] .
cado:Api_Pod        cmp:hasComplianceRequirement [ rdf:type cmp:pss_restricted ] .
cado:Cache_Pod      cmp:hasComplianceRequirement [ rdf:type cmp:custom_standard ] .
```

- **Inheritance.** A unit inherits the requirements of the namespaces and services that group
  it, through the property chain `cado:groupedBy ∘ cmp:hasComplianceRequirement`. Above,
  `Api_Pod` must meet NSA/CISA (at least high), SOC 2 (at least medium) and PSS Restricted.
- **Standard and severity together.** Keeping both on one individual lets a unit that inherits
  from several groups keep each severity with its own standard.
- **Subsumption.** A `pss_restricted` requirement is also `pss_baseline`.
- **Contradictions.** The standard classes are disjoint, and so are the severity classes. Two
  standards, or two severities, on one requirement make the ontology inconsistent, and the
  reasoner reports it.
- **Unnamed requirements.** Requirements are usually written as blank nodes, as above. The
  Engine gives each one a stable IRI, from its holder and types, before it stores and reasons
  over the A-Box: the OWL API returns only named individuals from the reasoner, so inherited
  blank-node requirements would otherwise be lost. Named requirements are kept as they are.
- **Imports.** An A-Box with requirements imports the compliance module
  (`owl:imports cmp:`), which imports CADO. Without it, OWL API parsers read
  `cmp:hasComplianceRequirement` as an annotation property and drop the requirements.

### Standards and severities

| Class | Key | Standard |
|---|---|---|
| `cmp:cis_aks` | `cis-aks` | CIS Azure AKS Benchmark v2.0.0 |
| `cmp:cis_eks` | `cis-eks` | CIS Amazon EKS Benchmark v2.0.0 |
| `cmp:cis_gke` | `cis-gke` | CIS Google GKE Benchmark v2.0.0 |
| `cmp:cis_kubernetes` | `cis-kubernetes` | CIS Kubernetes Benchmark v2.0.1 |
| `cmp:iso27001` | `iso27001` | ISO 27001 |
| `cmp:nist_800_53` | `nist-800-53` | NIST SP 800-53 |
| `cmp:nsa_cisa` | `nsa-cisa` | NSA/CISA Kubernetes Hardening |
| `cmp:pci_dss` | `pci-dss` | PCI DSS |
| `cmp:pss_baseline` | `pss-baseline` | Pod Security Standards - Baseline |
| `cmp:pss_restricted` | `pss-restricted` | Pod Security Standards - Restricted |
| `cmp:rbac_best_practices` | `rbac-best-practices` | RBAC Best Practices |
| `cmp:rbi` | `rbi` | RBI Master Directions (IT Governance + IT Outsourcing) |
| `cmp:soc2` | `soc2` | SOC 2 Type II |
| `cmp:custom_standard` | `custom` | The company's own standard |

The 13 keys are those of the Nirmata Kyverno policy repository
([nirmata/kyverno-policies](https://github.com/nirmata/kyverno-policies), `compliance/mappings.yaml`).
The company puts `custom` on the policies it chooses.

| Class | Key | Rank |
|---|---|---|
| `cmp:min_severity_low` | `low` | 1 |
| `cmp:min_severity_medium` | `medium` | 2 |
| `cmp:min_severity_high` | `high` | 3 |
| `cmp:min_severity_critical` | `critical` | 4 |

### How a policy is selected

A policy applies to an element when:

1. the element has, directly or through a group, a requirement of a standard;
2. the policy lists that standard's key in `policies.kyverno.io/standards`;
3. the policy's `policies.kyverno.io/severity` has at least the rank of the requirement's
   minimum severity (a policy without a severity is always selected);
4. the policy targets a Kubernetes kind of the element's class, as `cmp:kubernetes_kind`
   declares it.

| CADO class | `cmp:kubernetes_kind` | Bound to its objects by |
|---|---|---|
| `cado:deployment_unit` | Pod, Deployment, StatefulSet, DaemonSet, ReplicaSet, Job, CronJob | the label `nfr-shield-framework.github.io/element`, whose value is the local name of the element's IRI |
| `cado:service` | Service | the same label |
| `cado:namespace` | Namespace | its name, `cado:namespace_name` |

A policy that targets only kinds that no class carries, such as Role, ServiceAccount, Ingress,
ResourceQuota or Secret, is bound to no element: any requirement whose standard and minimum
severity select it installs it for the whole cluster.

## Checks before reasoning

OWL works under the open-world assumption and does not report what is missing, so
`shapes.ttl` checks an A-Box before the reasoner runs. The knowledge base (RDF4J's ShaclSail)
rejects any write that breaks them.

| Shape | Checks that |
|---|---|
| Requirement holder | only deployment units, namespaces, services or networks have requirements |
| Requirement standard | every requirement is of one of the 14 concrete standard classes |
| Requirement classes | a requirement is typed only with classes of the compliance module, which catches misspelt classes |
| Requirement attached | no requirement is left without a holder |
| Element label | the local name of every deployment unit and service is a valid Kubernetes label value |
| Namespace name | a namespace with requirements has one valid `cado:namespace_name` |

[docs/shapes.md](docs/shapes.md) explains each shape in Greek, with the cases it rejects.

Every shape is tested in RDF4J as well as in pySHACL, because RDF4J ignores SHACL features it
does not support without telling the client. In RDF4J 5.2.2:

- paths with `rdfs:subClassOf*` and `sh:xone` are not supported;
- an `sh:in` on `rdf:type` is also checked against every superclass of each type, so a
  superclass given to a class of the compliance module must be added to the list in
  *Requirement classes*;
- a result reports the property shape that produced it, so `sh:message` goes on the property
  shape, not on the node shape that contains it.

## Debugging tools

These help develop and check the ontology. The Engine does not use them.

```
pip install -r tests/requirements.txt

# pySHACL and owlrl: no T-Box individuals, the 14 invalid A-Boxes rejected by the shapes,
# the 4 contradictions found by the reasoner, inheritance, and the 9 rows of the shop's
# compliance matrix
python tests/check_compliance.py

# The same A-Box cases in RDF4J's SHACL engine, compared with pySHACL
docker compose up -d rdf4j
RDF4J_URL=http://localhost:8080/rdf4j-server python tests/check_rdf4j.py

# Load the T-Box and the shapes into the repository "cado" (settings in scripts/load-tbox.conf)
docker compose run --rm tbox-loader
```

- `tests/cases.py` holds the A-Box cases shared by the two checks.
- `tests/check_rdf4j.py` creates a throwaway in-memory repository and deletes it at the end.
- `queries/compliance-matrix.rq` is the compliance matrix query: one row per element and
  standard, with the minimum severity. The Engine keeps its own copy.

## License

MIT, see [LICENSE](LICENSE).
