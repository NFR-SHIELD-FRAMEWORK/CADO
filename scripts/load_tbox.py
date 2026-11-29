#!/usr/bin/env python3
"""Load the T-Box into an RDF4J repository, one named graph per ontology file.

Each file listed in TBOX_FILES is a Turtle ontology. It is uploaded unchanged
into the named graph that carries its ontology IRI, so CADO lands in
<http://www.semanticweb.org/container-ontologies/2024/> and the NFR module in
<https://nfr-shield-framework.github.io/ontology/nfr/>. Imports are not merged:
an owl:imports is satisfied by the imported ontology's graph sitting in the
same repository, and the script refuses a set of files that leaves an import
unsatisfied. Uploading a file replaces its graph, so running again is safe.

Settings come from a KEY=value config file (default: load-tbox.conf next to
this script). Environment variables with the same name override the file.

Usage:
    python load_tbox.py [--config PATH] [--dry-run]

Outside the compose setup, point it at the files and the server yourself:
    ONTOLOGY_DIR=ontology_files RDF4J_URL=http://localhost:8080/rdf4j-server \\
        python scripts/load_tbox.py
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import requests
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF

DEFAULTS = {
    "RDF4J_URL": "http://rdf4j:8080/rdf4j-server",
    "REPOSITORY_ID": "cado",
    "TBOX_FILES": "tbox/entity.ttl,tbox/nfr.ttl",
    "STORE_TYPE": "native",
    "WAIT_TIMEOUT_S": "120",
}
SAIL_TYPES = {"native": "openrdf:NativeStore", "memory": "openrdf:MemoryStore"}
REPO_CONFIG_TEMPLATE = """\
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix rep:  <http://www.openrdf.org/config/repository#> .
@prefix sr:   <http://www.openrdf.org/config/repository/sail#> .
@prefix sail: <http://www.openrdf.org/config/sail#> .
[] a rep:Repository ;
   rep:repositoryID "{repo_id}" ;
   rdfs:label "CADO knowledge base" ;
   rep:repositoryImpl [
      rep:repositoryType "openrdf:SailRepository" ;
      sr:sailImpl [ sail:sailType "{sail_type}" ]
   ] .
"""
HTTP_TIMEOUT_S = 60


class ConfigError(Exception):
    pass


@dataclass
class Settings:
    rdf4j_url: str
    repository_id: str
    tbox_files: list[Path]
    store_type: str
    wait_timeout_s: int


@dataclass
class OntologyFile:
    path: Path
    iri: str
    imports: set[str]
    triples: int


# ---- configuration ---------------------------------------------------------

def read_config_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"{path}:{lineno}: expected KEY=value")
        key, value = (part.strip() for part in line.split("=", 1))
        if key not in DEFAULTS:
            raise ConfigError(f"{path}:{lineno}: unknown key '{key}' (allowed: {', '.join(DEFAULTS)})")
        if len(value) >= 2 and value[0] == value[-1] == '"':
            value = value[1:-1]
        values[key] = value
    return values


def load_settings(config_path: Path | None, ontology_dir: Path) -> Settings:
    explicit = config_path is not None or "CONFIG_FILE" in os.environ
    path = config_path or Path(os.environ.get("CONFIG_FILE", Path(__file__).with_name("load-tbox.conf")))

    raw = dict(DEFAULTS)
    if path.is_file():
        print(f"Using config {path}")
        raw.update(read_config_file(path))
    elif explicit:
        raise ConfigError(f"config file not found: {path}")
    else:
        print(f"No config at {path}, using defaults")
    raw.update({k: os.environ[k] for k in DEFAULTS if k in os.environ})

    url = raw["RDF4J_URL"].rstrip("/")
    if not re.match(r"^https?://", url):
        raise ConfigError("RDF4J_URL must start with http:// or https://")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", raw["REPOSITORY_ID"]):
        raise ConfigError("REPOSITORY_ID may only contain A-Z a-z 0-9 _ -")
    if raw["STORE_TYPE"] not in SAIL_TYPES:
        raise ConfigError("STORE_TYPE must be 'native' or 'memory'")
    if not raw["WAIT_TIMEOUT_S"].isdigit():
        raise ConfigError("WAIT_TIMEOUT_S must be a whole number of seconds")

    names = [n.strip() for n in raw["TBOX_FILES"].split(",") if n.strip()]
    if not names:
        raise ConfigError("TBOX_FILES must name at least one file")
    files = []
    for name in names:
        file = Path(name) if Path(name).is_absolute() else ontology_dir / name
        if file.suffix.lower() != ".ttl":
            raise ConfigError(f"{name}: only Turtle (.ttl) files are loaded")
        if not file.is_file():
            raise ConfigError(f"T-Box file not found: {file}")
        files.append(file)

    return Settings(
        rdf4j_url=url,
        repository_id=raw["REPOSITORY_ID"],
        tbox_files=files,
        store_type=raw["STORE_TYPE"],
        wait_timeout_s=int(raw["WAIT_TIMEOUT_S"]),
    )


# ---- ontology files --------------------------------------------------------

def read_ontology(path: Path) -> OntologyFile:
    graph = Graph()
    try:
        graph.parse(path, format="turtle")
    except Exception as exc:  # rdflib raises several unrelated types for bad syntax
        raise ConfigError(f"{path.name}: not valid Turtle: {exc}") from None
    headers = [s for s in graph.subjects(RDF.type, OWL.Ontology) if isinstance(s, URIRef)]
    if len(headers) != 1:
        raise ConfigError(f"{path.name}: expected one owl:Ontology with an IRI, found {len(headers)}")
    iri = headers[0]
    imports = {str(o) for o in graph.objects(iri, OWL.imports)}
    return OntologyFile(path=path, iri=str(iri), imports=imports, triples=len(graph))


def check_plan(files: list[OntologyFile]) -> None:
    seen: dict[str, Path] = {}
    for file in files:
        if file.iri in seen:
            raise ConfigError(f"{seen[file.iri].name} and {file.path.name} have the same ontology IRI <{file.iri}>")
        seen[file.iri] = file.path
    for file in files:
        for missing in sorted(file.imports - seen.keys()):
            raise ConfigError(f"{file.path.name} imports <{missing}>, which no file in TBOX_FILES provides")


# ---- RDF4J REST client -----------------------------------------------------

class Rdf4jClient:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def _check(self, response: requests.Response, action: str) -> requests.Response:
        if not response.ok:
            raise RuntimeError(f"{action} failed: HTTP {response.status_code} {response.text.strip()[:500]}")
        return response

    def wait_until_up(self, timeout_s: int) -> None:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                if self.session.get(self._url("protocol"), timeout=5).ok:
                    return
            except requests.RequestException:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError(f"RDF4J is not reachable at {self.base_url}")
            time.sleep(2)

    def repository_exists(self, repo_id: str) -> bool:
        return self.session.get(self._url(f"repositories/{repo_id}/size"), timeout=HTTP_TIMEOUT_S).status_code == 200

    def create_repository(self, repo_id: str, sail_type: str) -> None:
        body = REPO_CONFIG_TEMPLATE.format(repo_id=repo_id, sail_type=sail_type)
        self._check(self.session.put(self._url(f"repositories/{repo_id}"), data=body.encode("utf-8"),
                                     headers={"Content-Type": "text/turtle"}, timeout=HTTP_TIMEOUT_S),
                    f"creating repository '{repo_id}'")

    def replace_graph(self, repo_id: str, graph_iri: str, ttl: Path) -> None:
        """SPARQL 1.1 Graph Store Protocol: PUT replaces the graph's contents."""
        with ttl.open("rb") as fh:
            self._check(self.session.put(self._url(f"repositories/{repo_id}/rdf-graphs/service"),
                                         params={"graph": graph_iri}, data=fh,
                                         headers={"Content-Type": "text/turtle"}, timeout=HTTP_TIMEOUT_S),
                        f"loading {ttl.name} into graph <{graph_iri}>")

    def size(self, repo_id: str, graph_iri: str | None = None) -> int:
        params = {"context": f"<{graph_iri}>"} if graph_iri else None
        response = self._check(self.session.get(self._url(f"repositories/{repo_id}/size"), params=params,
                                                timeout=HTTP_TIMEOUT_S),
                               f"reading size of '{repo_id}'")
        return int(response.text.strip())


# ---- loading ---------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Load the T-Box into RDF4J, one named graph per ontology file.")
    parser.add_argument("--config", type=Path, help="path to the KEY=value config file")
    parser.add_argument("--dry-run", action="store_true", help="check the files, show what would be loaded and exit")
    args = parser.parse_args()

    ontology_dir = Path(os.environ.get("ONTOLOGY_DIR", "/ontology"))

    try:
        settings = load_settings(args.config, ontology_dir)
        files = [read_ontology(path) for path in settings.tbox_files]
        check_plan(files)
    except ConfigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"RDF4J_URL={settings.rdf4j_url} REPOSITORY_ID={settings.repository_id} "
          f"STORE_TYPE={settings.store_type} WAIT_TIMEOUT_S={settings.wait_timeout_s}")
    for file in files:
        print(f"   {file.path.name} -> graph <{file.iri}> ({file.triples} triples)")
    if args.dry_run:
        return 0

    client = Rdf4jClient(settings.rdf4j_url)
    repo_id = settings.repository_id
    try:
        print(f"Waiting up to {settings.wait_timeout_s}s for RDF4J at {settings.rdf4j_url} ...")
        client.wait_until_up(settings.wait_timeout_s)
        if not client.repository_exists(repo_id):
            print(f"Creating repository '{repo_id}' ({settings.store_type} store)")
            client.create_repository(repo_id, SAIL_TYPES[settings.store_type])
        for file in files:
            print(f"== {file.path.name} -> <{file.iri}>")
            client.replace_graph(repo_id, file.iri, file.path)
            print(f"   statements in graph: {client.size(repo_id, file.iri)}")
        print(f"Statements in repository '{repo_id}': {client.size(repo_id)}")
    except (RuntimeError, requests.RequestException, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
