"""Measure real published repository integrity, without making clinical claims."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

def lines(path):
    with path.open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]

def audit(repository):
    data=repository/'site/data'
    nodes=lines(data/'graph/nodes.jsonl')+lines(data/'graph/catalog_nodes.jsonl')
    edges=lines(data/'graph/edges.jsonl')
    manifest=json.loads((data/'snapshot-manifest.json').read_text(encoding='utf-8'))
    architecture=json.loads((data/'architecture-evidence.json').read_text(encoding='utf-8'))
    known={x['id'] for x in nodes};edge_ids={x['id'] for x in edges}
    missing_endpoints=[e['id'] for e in edges if e['subject_id'] not in known or e['object_id'] not in known]
    referenced_nodes=[];referenced_edges=[]
    for component in architecture.get('components',[]):
        for path in component.get('evidence_paths',[]):
            referenced_nodes.extend(path.get('node_ids',[]))
            referenced_edges.extend(e['id'] if isinstance(e,dict) else e for e in path.get('edges',[]))
    missing_arch_nodes=sorted(set(referenced_nodes)-known)
    missing_arch_edges=sorted(set(referenced_edges)-edge_ids)
    edge_counts=Counter(e.get('predicate') for e in edges)
    expected=manifest['counts']
    measurements={
        'totalNodes':len(nodes),'uniqueNodes':len(known),'totalEdges':len(edges),'uniqueEdges':len(edge_ids),
        'missingGraphEndpoints':len(missing_endpoints),'architectureComponents':len(architecture.get('components',[])),
        'architectureNodeReferences':len(referenced_nodes),'architectureEdgeReferences':len(referenced_edges),
        'missingArchitectureNodes':len(missing_arch_nodes),'missingArchitectureEdges':len(missing_arch_edges),
        'reportedTotalNodes':expected['total_nodes'],'reportedEdges':expected['edges'],
        'snapshotHashMatches':architecture.get('graph_snapshot_hash')==manifest.get('snapshot_hash'),
    }
    results={
        'graphIntegrity':not missing_endpoints and len(nodes)==len(known) and len(edges)==len(edge_ids),
        'architectureReferencesResolve':not missing_arch_nodes and not missing_arch_edges and bool(referenced_nodes),
        'publishedCountsMatch':len(nodes)==expected['total_nodes'] and len(edges)==expected['edges'],
        'snapshotHashMatches':measurements['snapshotHashMatches'],
    }
    files=['graph/nodes.jsonl','graph/catalog_nodes.jsonl','graph/edges.jsonl','architecture-evidence.json','snapshot-manifest.json']
    provenance=[{'path':'site/data/'+name,'sha256':hashlib.sha256((data/name).read_bytes()).hexdigest()} for name in files]
    return {'repository':'himanshu5trpth/healthcare-world-model-kg','measurements':measurements,'results':results,
            'missingEndpointExamples':missing_endpoints[:10],'missingArchitectureNodeExamples':missing_arch_nodes[:10],
            'missingArchitectureEdgeExamples':missing_arch_edges[:10],'inputFiles':provenance,
            'limitations':['Counts and ID resolution establish structural consistency, not factual truth.',
                          'Curated evidence paths are not exhaustive literature coverage.',
                          'No source paper was re-evaluated and no clinical effectiveness was tested.'],
            'recommendations':['Keep ID checks in publication CI.','Show source-access and evidence limits beside research claims.',
                               'Separate structural graph validity from scientific support.']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('repository',type=Path);p.add_argument('--output',type=Path)
    a=p.parse_args();result=audit(a.repository)
    text=json.dumps(result,indent=2)+'\n'
    if a.output:a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(text,encoding='utf-8')
    print(text)
    # Measurement succeeded even if the hypothesis is contradicted. Interpretation is separate.
if __name__=='__main__':main()
