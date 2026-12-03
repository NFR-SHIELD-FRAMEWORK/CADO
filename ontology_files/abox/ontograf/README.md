# Named copy for OntoGraf

`instances_microservice_named.ttl` is a scratch copy of
`../instances_microservice.ttl` for viewing in Protégé's OntoGraf. One
difference: the four compliance requirements, which the original writes as
blank nodes, are named individuals here (`req:…`). OntoGraf does not draw
anonymous individuals, so in the original the
`cmp:hasComplianceRequirement` arcs are invisible.

The IRIs mirror the scheme the Engine will use for unnamed requirements:
holder + standard key + minimum severity (PLAN.md, section 1), e.g.

```
https://example.com/architecture/shop/requirement/Shop_Namespace/nsa-cisa/high
```

written here as `req:Shop_Namespace__nsa-cisa__high`, because Turtle prefixed
names cannot contain `/`.

## How to open

In Protégé: `File → Open… → instances_microservice_named.ttl` (the local
`catalog-v001.xml` resolves the imports to `../../tbox/`). Then
`Window → Tabs → OntoGraf`, search for `Shop_Namespace`, add the individual
(not the `namespace` class) and expand with the `+` button.

The copy still passes the SHACL shapes of `tbox/shapes.ttl`: the named
requirements are typed with the same compliance classes as the blank nodes
were.

Not used by the tests and not loaded by the Engine — safe to edit or delete.
