import { build } from "esbuild";
import { readFileSync, writeFileSync, copyFileSync, mkdirSync } from "node:fs";
mkdirSync('dist',{recursive:true});
const licenses=[
  ['Appkin','../licenses/Appkin-APACHE-2.0.txt'],['HMHarness','../licenses/HMHarness-MIT.txt'],
  ...['react','react-dom','scheduler','lucide-react'].map(n=>[n,'node_modules/'+n+'/LICENSE'])
];
writeFileSync("dist/licenses.txt",readFileSync('../THIRD_PARTY.md','utf8') + '\n\n' +
  licenses.map(([name,path])=>name+'\n\n'+readFileSync(path,'utf8')).join('\n\n'));
for (const name of ['index.html','symbol.svg']) copyFileSync(name,'dist/'+name);
await build({entryPoints:['src/studio.tsx'],bundle:true,format:'esm',target:['chrome119','edge119'],
  minify:true,legalComments:'inline',outfile:'dist/studio.js',charset:'utf8',jsx:'automatic',
  define:{'process.env.NODE_ENV':'"production"'},banner:{js:'/*! HarmoFlow · Third-party licenses at /licenses.txt */'}});
