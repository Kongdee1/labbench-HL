import {plan, bottles} from '../v1/engine.js';
// Export v1 polynomials, not sampled or hand-edited trajectories.
const routes={};
for(let from=1;from<=5;from++){
 const {steps}=plan({from,to:6-from});
 routes[from]=steps.map(({name,phase,t,dt,start,end})=>({name,phase,t,dt,start,end}));
}
console.log(JSON.stringify({routes,bottles}));
