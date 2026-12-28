"""docs/shapes.ttl の規則で全データを検査する(数分かかる)。
usage: python 07_shacl.py <repo_dir>      (rdflib, pyshacl が必要)
"""
import gzip, pathlib, sys
import pyshacl, rdflib

R = pathlib.Path(sys.argv[1])
g = rdflib.Graph().parse(data=gzip.open(R / "docs/data/kanjigo.ttl.gz").read(), format="turtle")
n = len(g)
g.parse(R / "docs/vocab.ttl")
ok, _, text = pyshacl.validate(g, shacl_graph=rdflib.Graph().parse(R / "docs/shapes.ttl"), advanced=False)
print("triples", n, "conforms", ok)
if not ok:
    sys.exit(text[:4000])
