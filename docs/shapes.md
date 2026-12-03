# Οι έλεγχοι SHACL (`shapes.ttl`)

Το [`ontology_files/tbox/shapes.ttl`](../ontology_files/tbox/shapes.ttl) έχει 6 κανόνες SHACL.
Ελέγχουν το A-Box του αρχιτέκτονα πριν το χρησιμοποιήσει ο reasoner ή το Engine.

## Ανοιχτός και κλειστός κόσμος

Η OWL θεωρεί ότι ό,τι δεν έχει γραφτεί είναι απλώς **άγνωστο**, όχι λάθος (υπόθεση ανοιχτού
κόσμου). Γι' αυτό ο reasoner δεν λέει ποτέ «εδώ λείπει κάτι». Το πολύ βγάζει νέα συμπεράσματα,
ή δηλώνει το ontology ασυνεπές όταν βρει αντίφαση.

Τα SHACL shapes κάνουν το αντίθετο (υπόθεση κλειστού κόσμου). Ελέγχουν μόνο ό,τι γράφτηκε, και
αναφέρουν ως λάθος ό,τι λείπει ή δεν ανήκει σε μια λίστα. Πιάνουν δηλαδή τα λάθη που η OWL
αφήνει να περάσουν σιωπηλά. Τέτοιο είναι ένα requirement χωρίς standard, που δεν επιλέγει καμία
policy και δεν βγάζει κανένα μήνυμα.

## Πότε τρέχουν

- **Πριν από τον reasoner**, πάνω στο T-Box και στα triples που έγραψε ο αρχιτέκτονας. Μετά το
  reasoning, το `rdfs:domain` θα είχε ήδη αλλάξει σιωπηλά τον τύπο ενός λάθος κόμβου, και ο
  έλεγχος θα περνούσε.
- **Στη βάση γνώσης.** Το RDF4J (ShaclSail) απορρίπτει κάθε εγγραφή που παραβιάζει έναν κανόνα.

## Τι δεν ελέγχουν

- **Αντιφάσεις.** Ό,τι μπορεί να το πιάσει η OWL, το αφήνουν σε αυτήν. Οι κλάσεις των standards
  δηλώνονται ξένες μεταξύ τους (`owl:AllDisjointClasses` στο `compliance.ttl`), και το ίδιο οι
  κλάσεις των severities. Ένα requirement με δύο από αυτές κάνει το ontology ασυνεπές, και το
  αναφέρει ο reasoner:

  ```turtle
  cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:soc2 ] .                              # δύο standards
  cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:custom_standard , cmp:pci_dss ] .                    # custom και standard του αποθετηρίου
  cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:cis_eks , cmp:cis_aks ] .                            # δύο CIS benchmarks
  cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:min_severity_low , cmp:min_severity_high ] .  # δύο severities
  ```

  Εξαίρεση: το `pss_restricted` είναι υποκλάση του `pss_baseline`, άρα ένα requirement
  `pss_restricted` είναι και `pss_baseline` χωρίς αντίφαση.
- **Τα manifests.** Αυτά τα ελέγχουν οι policies του Kyverno, όχι τα shapes.

## Οι κανόνες με μια ματιά

| Shape | Ελέγχει | Κανόνας |
|---|---|---|
| [`RequirementHolder`](#1-requirementholder-ποιος-μπορεί-να-έχει-requirement) | όποιον έχει requirement | να είναι deployment unit, namespace, service ή network |
| [`RequirementStandard`](#2-requirementstandard-κάθε-requirement-έχει-συγκεκριμένο-standard) | κάθε requirement | να είναι μίας από τις 14 συγκεκριμένες κλάσεις standard |
| [`RequirementClasses`](#3-requirementclasses-κλειστή-λίστα-επιτρεπτών-τύπων) | κάθε requirement | να έχει τύπους μόνο από τη λίστα του `compliance.ttl` |
| [`RequirementAttached`](#4-requirementattached-κανένα-ορφανό-requirement) | κάθε `cmp:compliance_requirement` | να ανήκει σε κάποιο στοιχείο |
| [`ElementLabel`](#5-elementlabel-το-όνομα-κάθε-στοιχείου-πρέπει-να-είναι-έγκυρο-kubernetes-label) | κάθε deployment unit και service | το τοπικό όνομα του IRI να είναι έγκυρη τιμή label |
| [`NamespaceName`](#6-namespacename-ένα-namespace-με-requirements-χρειάζεται-όνομα) | κάθε namespace με requirements | να έχει ακριβώς ένα έγκυρο `cado:namespace_name` |

Στα παραδείγματα που ακολουθούν:

```turtle
@prefix cado: <http://www.semanticweb.org/container-ontologies/2024/> .
@prefix cmp:  <https://nfr-shield-framework.github.io/ontology/compliance/> .
@prefix :     <urn:example:architect#> .
```

Είναι περιπτώσεις που δοκιμάστηκαν στο RDF4J 5.2.2 (βλ. [Έλεγχος](#έλεγχος)).

## 1. `RequirementHolder`: ποιος μπορεί να έχει requirement

- **Ελέγχει:** κάθε κόμβο που έχει `cmp:hasComplianceRequirement` (`sh:targetSubjectsOf`).
- **Κανόνας:** ο κόμβος πρέπει να είναι `cado:deployment_unit` ή `cado:group_by` (namespace,
  service ή network).
- **Γιατί χρειάζεται:** στο `compliance.ttl` το property έχει `rdfs:domain` αυτές τις δύο
  κλάσεις. Στην OWL όμως το domain δεν απαγορεύει τίποτα, απλώς οδηγεί σε συμπέρασμα. Αν ένα
  image έχει requirement, ο reasoner συμπεραίνει ότι το image είναι deployment unit ή
  group_by. Το shape αντίθετα το αναφέρει ως λάθος.

Απορρίπτονται:

```turtle
cado:Api_Image  cmp:hasComplianceRequirement [ a cmp:nsa_cisa ] .   # ένα image
cado:Kubernetes cmp:hasComplianceRequirement [ a cmp:nsa_cisa ] .   # η πλατφόρμα
```

## 2. `RequirementStandard`: κάθε requirement έχει συγκεκριμένο standard

- **Ελέγχει:** κάθε requirement, δηλαδή κάθε τιμή του `hasComplianceRequirement`
  (`sh:targetObjectsOf`).
- **Κανόνας:** το requirement πρέπει να ανήκει σε μία από τις 14 συγκεκριμένες κλάσεις. Είναι
  τα 13 κλειδιά του αποθετηρίου Nirmata και το `custom_standard`.
- **Τι πιάνει:** requirement χωρίς τύπο, ή με μόνο αφηρημένο τύπο (`cmp:standard_requirement`,
  `cmp:cis_benchmark`). Για την OWL αυτό είναι απλώς «άγνωστο standard». Στην πράξη το Engine
  δεν επιλέγει καμία policy και δεν βγάζει κανένα μήνυμα.
- **Γιατί οι κλάσεις γράφονται μία-μία:** το RDF4J αγνοεί shapes με path `rdfs:subClassOf*` και
  παραλείπει σιωπηλά το `sh:xone` (βλ. [Συντήρηση](#συντήρηση)). Γι' αυτό ο κανόνας
  χρησιμοποιεί `sh:or`, που σημαίνει «τουλάχιστον ένα». Το «ακριβώς ένα» το εξασφαλίζουν οι
  ξένες μεταξύ τους κλάσεις στην OWL.

Απορρίπτονται:

```turtle
cado:Api_Pod cmp:hasComplianceRequirement [ ] .                                     # χωρίς τύπο
cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:min_severity_high ] .             # μόνο severity
cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:cis_benchmark ] .                 # μόνο η οικογένεια CIS
cado:Api_Pod cmp:hasComplianceRequirement [ cmp:requiresStandard cmp:pci-dss ] .    # το παλιό στυλ, με individual
```

## 3. `RequirementClasses`: κλειστή λίστα επιτρεπτών τύπων

- **Ελέγχει:** πάλι κάθε requirement.
- **Κανόνας:** κάθε `rdf:type` του requirement πρέπει να είναι στη λίστα `sh:in`. Η λίστα
  περιέχει τις κλάσεις του `compliance.ttl` και το `owl:NamedIndividual`, που το προσθέτει το
  Protégé.
- **Τι πιάνει:** ορθογραφικά λάθη και ξένους τύπους. Το `cmp:min_severity_hgh` για την OWL
  είναι απλώς μια νέα κλάση, όχι λάθος. Έτσι το requirement μένει χωρίς ελάχιστη severity και
  **περνάνε όλες οι policies**, όποια severity κι αν έχουν. Ο κανόνας 2 δεν το πιάνει, γιατί το
  standard είναι σωστό.
- **Γιατί η λίστα έχει και τις αφηρημένες κλάσεις** (`compliance_requirement`,
  `standard_requirement`, `cis_benchmark`, `minimum_severity`): το RDF4J θεωρεί ότι ένα
  instance έχει ως `rdf:type` και τις υπερκλάσεις του τύπου του.

Απορρίπτονται:

```turtle
cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cmp:min_severity_hgh ] .   # λάθος ορθογραφία
cado:Api_Pod cmp:hasComplianceRequirement [ a cmp:pci_dss , cado:image ] .             # τύπος εκτός compliance.ttl
```

## 4. `RequirementAttached`: κανένα «ορφανό» requirement

- **Ελέγχει:** κάθε instance του `cmp:compliance_requirement` (`sh:targetClass`), άρα και των
  υποκλάσεών του, π.χ. κάθε `:r a cmp:pci_dss`.
- **Κανόνας:** με `sh:inversePath` και `sh:minCount 1`, τουλάχιστον ένας κόμβος πρέπει να
  δείχνει στο requirement μέσω `hasComplianceRequirement`.
- **Γιατί:** ένα requirement που δεν ανήκει πουθενά δεν εφαρμόζεται πουθενά. Η OWL δεν μπορεί
  να το αναφέρει. Ακόμα και με ένα restriction `owl:someValuesFrom`, απλώς θα υπέθετε ότι
  υπάρχει κάποιος κάτοχος που δεν έχει όνομα.

Οι κανόνες 2 και 3 ξεκινούν από το property, ενώ ο 4 από την κλάση. Μαζί καλύπτουν και τις δύο
κατευθύνσεις.

Απορρίπτεται:

```turtle
:orphan a cmp:pci_dss .
```

## 5. `ElementLabel`: το όνομα κάθε στοιχείου πρέπει να είναι έγκυρο Kubernetes label

- **Ελέγχει:** κάθε `cado:deployment_unit` και κάθε `cado:service`.
- **Κανόνας:** ένα `sh:pattern` πάνω στο ίδιο το IRI. Το τοπικό όνομα, δηλαδή ό,τι ακολουθεί το
  τελευταίο `/` ή `#`, πρέπει:
  - να έχει από 1 έως 63 χαρακτήρες,
  - να περιέχει μόνο γράμματα, ψηφία, `-`, `_` και `.`,
  - να αρχίζει και να τελειώνει με γράμμα ή ψηφίο.
- **Γιατί:** οι ομάδες συνδέουν τα Kubernetes objects με την αρχιτεκτονική μέσω του label
  `nfr-shield-framework.github.io/element=<τοπικό όνομα>`. Αν το όνομα δεν είναι έγκυρη τιμή
  label, η σύνδεση είναι αδύνατη.
- **Γιατί ελέγχονται όλα τα στοιχεία:** ακόμα και ένα unit χωρίς δικά του requirements
  κληρονομεί τα requirements των ομάδων του, μέσω του property chain
  `cado:groupedBy ∘ cmp:hasComplianceRequirement`.

Αυστηρά, αυτός ο κανόνας είναι έλεγχος μορφής και όχι κλειστού κόσμου. Η OWL δεν μπορεί καν να
εκφράσει περιορισμό στο κείμενο ενός IRI.

Απορρίπτονται:

```turtle
:api_ a cado:deployment_unit .                  # τελειώνει σε '_'
:aaaa…a a cado:deployment_unit .                # 64 χαρακτήρες
<urn:example:svc:x> a cado:service .            # χωρίς '/' ή '#': όλο το IRI είναι το «όνομα», με ':'
```

## 6. `NamespaceName`: ένα namespace με requirements χρειάζεται όνομα

- **Ελέγχει:** κάθε κόμβο που έχει requirements.
- **Κανόνας:** `sh:or( sh:not namespace , ακριβώς ένα έγκυρο namespace_name )`. Στην ουσία
  λέει: «**αν** είναι namespace, **τότε** πρέπει να έχει ακριβώς ένα `cado:namespace_name`».
  Το όνομα πρέπει να είναι έγκυρο όνομα namespace στο Kubernetes (DNS-1123 label):
  - έως 63 χαρακτήρες,
  - μόνο πεζά γράμματα, ψηφία και `-`,
  - αρχή και τέλος με γράμμα ή ψηφίο.
- **Γιατί:** το namespace της αρχιτεκτονικής συνδέεται με το Kubernetes Namespace μέσω του
  label `kubernetes.io/metadata.name`, που το Kubernetes βάζει σε κάθε namespace. Χωρίς όνομα,
  που για την OWL είναι απλώς «άγνωστο», δεν υπάρχει σύνδεση. Με δύο ονόματα δεν ξέρουμε ποιο
  ισχύει.
- Ισχύει μόνο για namespaces που έχουν requirements **απευθείας**.

Απορρίπτονται:

```turtle
:ns2 a cado:namespace ;                            # χωρίς όνομα
     cmp:hasComplianceRequirement [ a cmp:soc2 ] .
:ns3 a cado:namespace ; cado:namespace_name "Shop" ;   # κεφαλαίο γράμμα
     cmp:hasComplianceRequirement [ a cmp:soc2 ] .
```

## Συντήρηση

Το RDF4J (5.2.2) αγνοεί όσα χαρακτηριστικά του SHACL δεν υποστηρίζει, χωρίς να ενημερώσει τον
client. Γι' αυτό τα shapes είναι γραμμένα με περιορισμένο τρόπο, και δύο λίστες πρέπει να
ενημερώνονται με το χέρι:

| Αλλαγή στο `compliance.ttl` | Τι αλλάζεις στο `shapes.ttl` |
|---|---|
| Νέα κλάση standard | Την προσθέτεις στο `sh:or` του `RequirementStandard` και στο `sh:in` του `RequirementClasses` |
| Νέα κλάση severity | Την προσθέτεις στο `sh:in` του `RequirementClasses` |
| Νέα υπερκλάση σε κλάση του module, ακόμα και OWL restriction | Την προσθέτεις στο `sh:in` του `RequirementClasses`, αλλιώς το RDF4J απορρίπτει τα requirements αυτής της κλάσης |

Τι δεν υποστηρίζει το RDF4J 5.2.2:

- paths με `rdfs:subClassOf*`: το shape αγνοείται, γι' αυτό οι κλάσεις γράφονται μία-μία;
- `sh:xone`: παραλείπεται σιωπηλά, γι' αυτό ο κανόνας 2 χρησιμοποιεί `sh:or`.

Επίσης, ένα αποτέλεσμα αναφέρει ως πηγή το property shape που το έβγαλε. Γι' αυτό το
`sh:message` του κανόνα 3 μπαίνει στο property shape, όχι στο node shape που το περιέχει.

## Έλεγχος

Μια αλλαγή στα shapes ελέγχεται στο RDF4J, με το Engine, σε ένα repository μόνο για τον
έλεγχο. Φόρτωσε το T-Box με τα νέα shapes, και μετά ένα A-Box με την περίπτωση που πρέπει να
απορριφθεί:

```bash
docker compose up -d rdf4j
export RDF4J_REPOSITORY=shapes-check
nfr-shield tbox store ontology_files/tbox/entity.ttl ontology_files/tbox/compliance.ttl \
    --shapes ontology_files/tbox/shapes.ttl
nfr-shield architecture store λάθος-abox.ttl     # πρέπει να απορριφθεί, με exit 1
curl -X DELETE http://localhost:8080/rdf4j-server/repositories/shapes-check
```

Δοκίμασε πρώτα την περίπτωση με το παλιό `shapes.ttl` και μετά με το νέο: αν περνά και στα δύο,
το RDF4J αγνοεί σιωπηλά τον νέο κανόνα.
