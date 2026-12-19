from pathlib import Path
import re
base=Path('/groups/kareem/[用户]/L26_27_CUDSS_20261127/d1')
p=base/'model_p_d1.py';s=p.read_text()
s=s.replace("progress=[];t0=time.monotonic();status='completed'", "progress=[];t0=time.monotonic();status='completed';trace=[];iters=[]")
old="  if ok:\n   status='nonconverged_step_'+str(i);print('FAIL',status,flush=True);break\n  dr="
new="  if ok:\n   status='nonconverged_step_'+str(i);print('FAIL',status,flush=True);break\n  iters.append(int(ops.testIter()))\n  ops.reactions(); trace.append([float(ops.nodeDisp(tag(N,0),1)), float(sum(ops.nodeReaction(tag(0,j),1) for j in range(11)))])\n  dr="
assert s.count(old)==1;s=s.replace(old,new)
needle="result=dict(design=design,seed=seed,"
assert s.count(needle)==1;s=s.replace(needle,"result=dict(d1_trace=trace,d1_iterations=iters,design=design,seed=seed,")
p.write_text(s)
for name in ('Model1','Model1_sparse'):
 p=base/name/'dynamiccpu_d0.tcl';s=p.read_text()
 line=next(x for x in s.splitlines() if x.startswith('recorder Node -file reaction.txt'))
 assert line.endswith(' -dof 3 reaction;')
 s=s.replace(line,line+'\n'+line.replace('reaction.txt','base_shear.txt').replace(' -dof 3 reaction;',' -dof 1 reaction;'))
 needle='  puts "D0_STEP index=$is rc=$ok wall_s=$step_s"'
 assert s.count(needle)==1;s=s.replace(needle,needle+'\n  if {$ok == 0} {puts "D1_STEP_ITER index=$is count=[testIter] u=[nodeDisp 8804 1]"}')
 p.write_text(s)
# P repeat outputs must remain distinct despite the legacy result filename.
p=base/'job.sh';s=p.read_text()
needle='  grep -q \'DONE E completed\' "$RUN/p_${i}.log"'
assert s.count(needle)==1;s=s.replace(needle,needle+'\n  cp "$RUN/pout/E_16s_v3.json" "$RUN/pout/E_16s_repeat_${i}.json"')
needle='  echo "M_REPEAT_OK=$i" >> "$RUN/status.txt"'
assert s.count(needle)==1;s=s.replace(needle,needle+'\n  cp "$RUN/Model1/storyx.txt" "$RUN/coarse_storyx_${i}.txt"\n  cp "$RUN/Model1/base_shear.txt" "$RUN/coarse_base_shear_${i}.txt"')
needle="if python3 \"$RUN/model_p_d1.py\" --design E --seconds 16 --dt 0.08 --seed 17 > \"$RUN/p_sparse.log\" 2>&1 && grep -q 'DONE E completed' \"$RUN/p_sparse.log\"; then echo P_SWAP_OK >> \"$RUN/status.txt\"; else echo P_SWAP_FAILED >> \"$RUN/status.txt\"; fi"
assert s.count(needle)==1;s=s.replace(needle,needle.replace('then echo P_SWAP_OK','then cp "$RUN/pout/E_16s_v3.json" "$RUN/pout/E_16s_sparse.json"; echo P_SWAP_OK'))
p.write_text(s)
print('TRACE_STAGED')
