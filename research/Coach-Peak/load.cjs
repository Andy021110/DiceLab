'use strict';
const {one}=require('../Coach-Transfer/run.cjs');
for(const f of ['transfer','coach-current','peak-tables','peak'])require('../../web/'+f+'.js');
module.exports={one};

