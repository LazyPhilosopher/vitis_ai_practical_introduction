#!/usr/bin/env python3
"""First run of our DPU: one picture, one network, one answer.
usage: python3 dpu_hello.py mnist_mlp.xmodel image.bin"""
import sys
import time

import numpy as np
import vart
import xir

# 1. Open the network, and take the part that is made for the DPU
graph = xir.Graph.deserialize(sys.argv[1])
parts = graph.get_root_subgraph().toposort_child_subgraph()
network = [p for p in parts if p.has_attr("device") and p.get_attr("device") == "DPU"][0]
print("made for the DPU", hex(network.get_attr("dpu_fingerprint")))

# 2. Open the DPU
runner = vart.Runner.create_runner(network, "run")
t_in = runner.get_input_tensors()[0]
t_out = runner.get_output_tensors()[0]
f_in = t_in.get_attr("fix_point")
f_out = t_out.get_attr("fix_point")
print("in ", t_in.dims, "f =", f_in)
print("out", t_out.dims, "f =", f_out)

# 3. The picture: 28 x 28 numbers from 0 to 1. The DPU wants q = r * 2^f, as 8-bit numbers
r = np.fromfile(sys.argv[2], dtype=np.float32)
q = np.clip(np.round(r * 2**f_in), -128, 127).astype(np.int8)
q_in = q.reshape(t_in.dims)
q_out = np.zeros(t_out.dims, dtype=np.int8)

# 4. Run it 1000 times. wait() comes back when the DPU reports "ready"
start = time.perf_counter()
for _ in range(1000):
    job = runner.execute_async([q_in], [q_out])
    runner.wait(job)
ms = time.perf_counter() - start        # seconds for 1000 runs = ms for one

# 5. The answer: ten numbers, and the largest one wins. r = q * 2^(-f)
points = q_out[0] * 2.0**-f_out
for digit in range(10):
    print(digit, "%7.2f" % points[digit])
print("answer: %d   (%.2f ms per picture)" % (points.argmax(), ms))

