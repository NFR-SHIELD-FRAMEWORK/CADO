"""A-Box cases shared by check_compliance.py (pySHACL, owlrl) and check_rdf4j.py (RDF4J).

Each case is Turtle added to abox/instances_microservice.ttl. GOOD must pass the shapes and
the reasoner; every BAD_SHACL case must be rejected by the shapes; every BAD_OWL case passes
the shapes and is left to the reasoner, which finds the ontology inconsistent.
"""

PREFIXES = """@prefix cado: <http://www.semanticweb.org/container-ontologies/2024/> .
@prefix cmp:  <https://nfr-shield-framework.github.io/ontology/compliance/> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix :     <urn:example:architect#> .
"""
GOOD = PREFIXES + """
cado:Shop_Namespace cmp:hasComplianceRequirement [ a cmp:nsa_cisa , cmp:min_severity_high ] .
cado:Api_Pod        cmp:hasComplianceRequirement [ a cmp:pss_restricted ] .
cado:Api_Service    cmp:hasComplianceRequirement [ a cmp:soc2 , cmp:min_severity_medium ] .
cado:Api_Container  cmp:hasComplianceRequirement :api_container_pci .
:api_container_pci a owl:NamedIndividual , cmp:pci_dss .
cado:Cache_Pod      cmp:hasComplianceRequirement [ a cmp:custom_standard ] .
"""
BAD_SHACL = {
    "holder is an image": "cado:Api_Image cmp:hasComplianceRequirement [ a cmp:nsa_cisa ] .",
    "holder is the platform": "cado:Kubernetes cmp:hasComplianceRequirement [ a cmp:nsa_cisa ] .",
    "requirement not typed": "cado:Api_Pod cmp:hasComplianceRequirement [ ] .",
    "only a minimum severity": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:min_severity_high ] .",
    "only the CIS family class": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:cis_benchmark ] .",
    "misspelt severity class": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:min_severity_hgh ] .",
    "old individual style": "cado:Api_Pod cmp:hasComplianceRequirement [ cmp:requiresStandard cmp:pci-dss ] .",
    "foreign type": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cado:image ] .",
    "requirement attached to nothing": ":orphan a cmp:pci_dss .",
    "unit name ends with '_'": ":api_ a cado:deployment_unit .",
    "unit name longer than 63": ":" + "a" * 64 + " a cado:deployment_unit .",
    "service name with ':'": "<urn:example:svc:x> a cado:service .",
    "namespace without a name": ":ns2 a cado:namespace ; cmp:hasComplianceRequirement [ a cmp:soc2 ] .",
    "namespace name in capitals": ":ns3 a cado:namespace ; cado:namespace_name \"Shop\" ; cmp:hasComplianceRequirement [ a cmp:soc2 ] .",
}
BAD_OWL = {
    "two standards": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:soc2 ] .",
    "custom and a repository standard": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:custom_standard , cmp:pci_dss ] .",
    "two CIS benchmarks": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:cis_eks , cmp:cis_aks ] .",
    "two minimum severities": "cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:min_severity_low , cmp:min_severity_high ] .",
}
