const {decode}=require("silk-wasm");
const fs=require("node:fs");
decode(fs.readFileSync(0),24000).then(({data})=>{
 if(!data.length)process.exit(1);
 process.stdout.write(data);
}).catch(()=>process.exit(1));
