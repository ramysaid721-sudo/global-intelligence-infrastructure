/** UPBE 0.1 portable validator and plan-only planner. */
export const UPBE_VERSION="0.1";
const obj=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const str=v=>typeof v==="string"&&v.trim().length>0;
const roles=new Set(["strategic_planner","systems_architect","researcher","software_engineer","ai_ml_engineer","database_engineer","security_reviewer","code_reviewer","testing_verification","performance_optimizer","documentation","integration_engineer","human_approver"]);
const top=new Set(["upbe_version","build_id","idempotency_key","project_id","goal","created_by_node_id","stages","budget","privacy","execution_policy"]);
const stageKeys=new Set(["stage_id","role","task","input_refs","output_artifact_refs","depends_on","required_scopes","acceptance_criteria","side_effect","requires_human_review"]);
const unknown=(o,a,p,e)=>Object.keys(o).forEach(k=>{if(!a.has(k))e.push(p+" contains unsupported field "+k);});
const secret=v=>Array.isArray(v)?v.some(secret):obj(v)?Object.entries(v).some(([k,x])=>new Set(["token","accesstoken","apikey","secret","password","privatekey","credentials","authorization"]).has(k.toLowerCase().replace(/[^a-z0-9]/g,""))||secret(x)):false;
export function validateBuildWorkflow(d){
 const e=[];if(!obj(d))return ["build workflow must be an object"];unknown(d,top,"workflow",e);
 if(d.upbe_version!=="0.1")e.push("upbe_version must equal 0.1");
 for(const k of ["build_id","idempotency_key","project_id","goal","created_by_node_id"])if(!str(d[k]))e.push(k+" must be a non-empty string");
 let ss=d.stages;if(!Array.isArray(ss)||!ss.length){e.push("stages must be a non-empty list");ss=[];}
 const ids=new Set(),by=new Map(),producers=new Map();
 ss.forEach((s,i)=>{const p="stages["+i+"]";if(!obj(s)){e.push(p+" must be an object");return;}unknown(s,stageKeys,p,e);
 const id=s.stage_id;if(!str(id))e.push(p+".stage_id must be a non-empty string");else if(ids.has(id))e.push("duplicate stage_id: "+id);else{ids.add(id);by.set(id,s);}
 if(!str(s.role)||!roles.has(s.role))e.push(p+".role is not a supported role");if(!str(s.task))e.push(p+".task must be a non-empty string");
 for(const k of ["input_refs","output_artifact_refs","depends_on","acceptance_criteria"]){if(!Array.isArray(s[k]))e.push(p+"."+k+" must be a list");else if(!s[k].every(str))e.push(p+"."+k+" items must be non-empty strings");}
 if(Array.isArray(s.output_artifact_refs))for(const ref of s.output_artifact_refs)if(str(ref)){if(producers.has(ref))e.push("duplicate output artifact reference: "+ref);else producers.set(ref,str(id)?id:"");}
 if(!Array.isArray(s.required_scopes)||!s.required_scopes.every(str))e.push(p+".required_scopes must be a list of non-empty strings");
 if(s.side_effect!==false)e.push(p+".side_effect must be false in UPBE 0.1");if(s.requires_human_review!==true)e.push(p+".requires_human_review must be true");
 });
 const graph=new Map();for(const [id,s] of by){if(!Array.isArray(s.depends_on))continue;graph.set(id,[]);const seen=new Set();for(const dep of s.depends_on){if(!str(dep))continue;if(dep===id)e.push("stage "+id+" cannot depend on itself");if(!by.has(dep))e.push("stage "+id+" depends on unknown stage "+dep);if(seen.has(dep))e.push("stage "+id+" has duplicate dependency "+dep);seen.add(dep);if(by.has(dep))graph.get(id).push(dep);}}
 const rem=new Map([...graph].map(([id,deps])=>[id,new Set(deps)]));const ready=[...rem].filter(([,v])=>!v.size).map(([id])=>id).sort();let visited=0;
 while(ready.length){const n=ready.shift();visited++;for(const other of [...rem.keys()].sort())if(rem.get(other).delete(n)&&!rem.get(other).size&&!ready.includes(other)){ready.push(other);ready.sort();}}
 const acyclic=visited===rem.size;if(!acyclic)e.push("stage dependency graph contains a cycle");
 if(acyclic){const cache=new Map();const ancestors=id=>{if(cache.has(id))return cache.get(id);const found=new Set();for(const dep of graph.get(id)||[]){found.add(dep);for(const a of ancestors(dep))found.add(a);}cache.set(id,found);return found;};
 for(const [id,s] of by)if(Array.isArray(s.input_refs))for(const ref of s.input_refs){const producer=producers.get(ref);if(producer!==undefined&&!ancestors(id).has(producer))e.push("stage "+id+" consumes artifact "+ref+" without depending on its producer "+producer);}}
 const b=d.budget;if(!obj(b))e.push("budget must be an object");else{unknown(b,new Set(["max_stages","max_retries_per_stage"]),"budget",e);for(const k of ["max_stages","max_retries_per_stage"])if(!Number.isSafeInteger(b[k])||b[k]<0)e.push("budget."+k+" must be a non-negative integer");if(Number.isSafeInteger(b.max_stages)&&ss.length>b.max_stages)e.push("stage count exceeds budget.max_stages");}
 const p=d.privacy;if(!obj(p))e.push("privacy must be an object");else{unknown(p,new Set(["private_data_shared_by_default","input_mode"]),"privacy",e);if(p.private_data_shared_by_default!==false)e.push("privacy.private_data_shared_by_default must be false");if(!["references_only","public_inline"].includes(p.input_mode))e.push("privacy.input_mode must be references_only or public_inline");}
 const x=d.execution_policy;if(!obj(x))e.push("execution_policy must be an object");else{unknown(x,new Set(["plan_only","execution_authorized","human_approval_required","external_side_effects_performed"]),"execution_policy",e);for(const [k,v] of Object.entries({plan_only:true,execution_authorized:false,human_approval_required:true,external_side_effects_performed:false}))if(x[k]!==v)e.push("execution_policy."+k+" must be "+v);}
 if(secret(d))e.push("workflow must not contain credentials or secret fields");return e;
}
export function buildWorkflowPlan(d){
 const e=validateBuildWorkflow(d);if(e.length)throw new TypeError("invalid UPBE workflow: "+e.join("; "));
 const by=new Map(d.stages.map(s=>[s.stage_id,s])),done=new Set(),layers=[];
 while(done.size<by.size){const layer=[...by.keys()].filter(id=>!done.has(id)&&by.get(id).depends_on.every(dep=>done.has(dep))).sort();if(!layer.length)throw new TypeError("UPBE dependency graph cannot be scheduled");layers.push(layer);for(const id of layer)done.add(id);}
 return {upbe_version:UPBE_VERSION,build_id:d.build_id,idempotency_key:d.idempotency_key,project_id:d.project_id,plan_only:true,execution_authorized:false,approval_status:"pending",external_side_effects_performed:false,parallel_layers:layers,stages:layers.flatMap(layer=>layer.map(stage_id=>{const s=by.get(stage_id);return {stage_id,role:s.role,task:s.task,input_refs:[...s.input_refs],output_artifact_refs:[...s.output_artifact_refs],depends_on:[...s.depends_on],required_scopes:[...s.required_scopes],retry_limit:d.budget.max_retries_per_stage,status:"planned",requires_human_review:true};}))};
}
