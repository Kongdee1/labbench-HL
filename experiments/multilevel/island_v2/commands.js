import { plan } from './plan.js';
import { bottleIds } from '../island_v1/engine.js';
console.log(JSON.stringify(bottleIds.flatMap((id) => [1, 2, 3, 4, 5].map((f) => plan(id, f)))));
