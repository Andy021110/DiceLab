'use strict';
const path=require('node:path'),fs=require('node:fs');
const data={adaptation:require('./adaptation.json'),ceilings:require('./ceilings.json'),field:require('./field/scores.json'),fresh:require('./field/fresh/scores.json'),history:require('./field/history/scores.json')};
fs.writeFileSync(path.resolve(__dirname,'../../web/peak-scores.js'),'window.PeakScores='+JSON.stringify(data)+';\n');
