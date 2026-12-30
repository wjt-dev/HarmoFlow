import { build } from "esbuild";
import { readFileSync, writeFileSync, copyFileSync, mkdirSync, readdirSync } from "node:fs";
mkdirSync('dist',{recursive:true});
const licenses=[
  ['Appkin','../licenses/Appkin-APACHE-2.0.txt'],['HMHarness','../licenses/HMHarness-MIT.txt'],
  ...['react','react-dom','scheduler','lucide-react'].map(n=>[n,'node_modules/'+n+'/LICENSE'])
];
for (const name of ['index.html','symbol.svg']) copyFileSync(name,'dist/'+name);
const {metafile}=await build({entryPoints:['src/studio.tsx'],bundle:true,format:'esm',target:['chrome119','edge119'],metafile:true,
  minify:true,legalComments:'inline',outfile:'dist/studio.js',charset:'utf8',jsx:'automatic',
  alias:{vue:'vue/dist/vue.runtime.esm-bundler.js'},
  define:{'process.env.NODE_ENV':'"production"',__VUE_OPTIONS_API__:'true',__VUE_PROD_DEVTOOLS__:'false',__VUE_PROD_HYDRATION_MISMATCH_DETAILS__:'false'},
  banner:{js:'/*! HarmoFlow · Third-party licenses at /licenses.txt */'}});
const linked = Object.values(metafile.outputs).flatMap(o=>Object.entries(o.inputs).filter(([,v])=>v.bytesInOutput>0).map(([p])=>p))
const packages = [...new Set(linked.map(p=>p.match(/^node_modules\/(?:@[^/]+\/)?[^/]+/)?.[0]).filter(Boolean))].sort()
if(linked.some(p=>p.includes('@vue/compiler-')))throw Error("Runtime Vue build required")
writeFileSync('dist/bundle.json',JSON.stringify({packages,outputs:metafile.outputs},null,2))
for(const dir of packages){
  if(licenses.some(([,p])=>p.startsWith(dir+"/")))continue
  const pkg=JSON.parse(readFileSync(dir+"/package.json","utf8"))
  const file=readdirSync(dir).find(n=>/^licen[sc]e(?:\.md|\.txt)?$/i.test(n))
  if(!file)throw Error("Missing notice for "+dir)
  licenses.push([pkg.name+" "+pkg.version,dir+"/"+file])
}
writeFileSync("dist/licenses.txt",readFileSync('../THIRD_PARTY.md','utf8') + '\n\n' +
  licenses.map(([name,path])=>name+'\n\n'+readFileSync(path,'utf8')).join('\n\n'));
