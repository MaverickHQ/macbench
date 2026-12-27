"""Prepare independent Lite workspaces without the private operator runtime."""
import argparse
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lite
from macbench import repair
from macbench.study import ANALYSIS, digest, require
from macbench.study.bridge import HINT, instructions

PROBE = """Use the local file and shell tools. No network or delegation.
Read token.txt. Replace the contents of input.txt with that token. Create copy.txt
with the same token. Run node check.mjs once. Do not edit any other file.
Report the printed result and stop."""
CHECK = b"""import {readFileSync,writeFileSync} from 'node:fs';
const read=p=>readFileSync(p,'utf8').trim();
if(!['input.txt','copy.txt'].every(p=>read(p)===read('token.txt')))process.exit(2);
writeFileSync('receipt.txt',read('token.txt'));
console.log('NODE_PROBE_OK');
"""

def synthetic():
    return {k:v.encode() for k,v in {
        "package.json":'{"type":"module","private":true}',
        "README.md":"Film Atlas demo. A Node timeline module serves two film collections. Run node scripts/test.mjs for smoke checks.",
        "BACKLOG.md":"Required: Play from release, resume from pause and verify both collections. Proposed: keyboard shortcuts.",
        "dist/graph.js":"""export const MAX_YEAR=2026,TICKS=100;
export const films=Array.from({length:process.env.ATLAS_DATASET==='mcu'?23:37},
 (_,i)=>({title:'Example '+i,year:1985+i}));""",
        "dist/timeline.js":"""export function releaseWindow(film,cutoff,maxYear,ticks){
 return {year:Math.max(film.year,Math.min(maxYear,cutoff))};
}
export function playbackStart(film,cutoff,maxYear,resuming=false){
 const start=film.year, year=releaseWindow(film,cutoff,maxYear).year;
 return resuming&&year<maxYear?year:start;
}""",
        "scripts/test.mjs":"""import assert from 'node:assert/strict';
import {playbackStart} from '../dist/timeline.js';
assert.equal(playbackStart({year:2001},2008,2020,true),2008);"""
    }.items()}

def tasks(repo=None):
    base=repair.original(repo) if repo else synthetic()
    require(not repo or repair.fingerprint(base)==repair.CLEAN,"Unknown Atlas revision")
    text=instructions((repair.FIXTURES/"repair.txt").read_text())
    token=secrets.token_hex(10).encode()
    return [(PROBE,{"check.mjs":CHECK,"input.txt":b"replace me","token.txt":token}),
            (HINT+ANALYSIS,{**base,"AGENTS.md":(HINT+ANALYSIS).encode()}),
            (HINT+text,{**repair.regressed(base),"AGENTS.md":text.encode()})]

def prepare(dest,repo=None):
    lite.baseline.verify(quiet=True)
    manifest={"fixture":"original" if repo else "synthetic","context":32768,"output":4096,"tasks":[]}
    work=tasks(repo)
    for ref,(prompt,files) in zip(lite.baseline.derive()["primary_a"][:3],work):
        slot=ref["slot"]
        fixture=digest([prompt,hashlib.sha256(CHECK).hexdigest()]) if slot=="L1" else repair.fingerprint(files)
        sha=hashlib.sha256(prompt.encode()).hexdigest()
        require(sha==ref["prompt"] and (not repo and slot!="L1" or fixture==ref["fixture"]),slot+" drift")
        manifest["tasks"].append(dict(slot=slot,seconds=int(ref["limit_s"]),prompt=sha,fixture=fixture))
    dest.mkdir(mode=0o700)
    for meta,(prompt,files) in zip(manifest["tasks"],work):
        repair.stage(files,dest/meta["slot"])
        (dest/(meta["slot"]+".txt")).write_text(prompt)
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

if __name__=="__main__":
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dest",type=Path)
    cli.add_argument("--atlas",type=Path)
    args=cli.parse_args()
    prepare(args.dest,args.atlas)
