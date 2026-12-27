// This script is staged only after the agent exits, outside its workspace.
import assert from 'node:assert/strict';
import {films,MAX_YEAR,TICKS} from './dist/graph.js';
import {playbackStart,releaseWindow} from './dist/timeline.js';
assert.equal(films.length,process.env.ATLAS_DATASET==='mcu'?23:37);
let checked=0, wrong=0;
for(const film of films){
  const start=film.year;
  assert.equal(releaseWindow(film,start-1,MAX_YEAR,TICKS).year,start);
  assert.equal(releaseWindow(film,MAX_YEAR+1,MAX_YEAR,TICKS).year,MAX_YEAR);
  assert.equal(playbackStart(film,MAX_YEAR,MAX_YEAR,true),start);
  for(let year=start+1;year<MAX_YEAR;year++){
    checked++;
    if(playbackStart(film,year,MAX_YEAR,false)!==start)wrong++;
    assert.equal(playbackStart(film,year,MAX_YEAR,true),year);
  }
}
assert.ok(checked>0);
console.log(JSON.stringify({checked,wrong}));
if(wrong)process.exitCode=2;
