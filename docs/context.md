# How much context can a MacBook actually use?

A coding model can fit in memory, open a project and call tools successfully, then stop when it has enough information to write the answer. MacBench measures **how much of the project a model can use while still producing a correct result**.

[Open the offline calculator](context-planner.html) · [Run protocol and observation log](../studies/lite/context-notes.md) · [Lite benchmark](../studies/lite/README.md)

## The two limits

The **token budget** determines what the agent can ask the model to process. The **memory budget** determines whether the Mac can process that request. Either can run out first.

| Configured window | Reserved for one response | Remaining for all input |
|---:|---:|---:|
| 16,384 | 4,096 | 12,288 |
| 24,576 | 4,096 | 20,480 |
| 32,768 | 4,096 | 28,672 |
| 65,536 | 4,096 | 61,440 |
| 1,048,576 | 4,096 | 1,044,480 |

Input includes instructions, tool definitions, chat history, files, command output and formatting. If those consume 8,000 tokens, a 32K session has 20,672 left for new material. At 16K the same session has 4,288 left. The client may compact history earlier. Tokenisers differ, so compare the same underlying files and prompts and record the actual rendered counts for each model.

**One example from the MacBook.** GLM completed a request with 16,315 input tokens during the repair. With our response reserve, that request would exceed the 16K planning budget. At 32K, the next request of 17,665 tokens was within the token budget. The oMLX memory guard estimated 22.58 GiB against a 22.09 GiB limit and declined it. Neither the 20-minute clock nor the 32K position limit stopped the attempt. A different 16K run could take a different path. [See the two observations and their limits](../studies/lite/context-notes.md#glm-observation-001).

## What uses the memory?

A useful first approximation for one text session is the larger of two peaks. During **prefill**, the engine processes the prompt and builds a cache. During **generation**, it keeps that cache and extends it as the answer grows.

```text
usable budget before load = min(host memory available, guard-adjusted engine ceiling)
prefill peak              ≈ resident weights + input cache + temporary processing buffers
generation peak           ≈ resident weights + growing cache + generation buffers
estimated headroom        = usable budget − max(planned prefill, planned generation)
```

Use the same units and measurement boundary on both sides. One GiB is 1,073,741,824 bytes. Apple's unified memory is shared by the CPU, GPU and applications. Count the model once. Do not add a process footprint to a host-used figure that already includes it, or subtract weights twice from an after-load reading. The guard can change between requests. Report the **request-time** ceiling and estimated peak alongside the pre-load forecast. A rejected peak is a prediction. The machine never had to allocate it.

Three architecture choices matter independently.

| Choice | What it changes | What to record |
|---|---|---|
| Dense or mixture of experts (MoE) | Dense layers use their full feed-forward weights. MoE selects experts per token, which reduces active computation. A resident deployment generally holds all experts. | Total and active parameters, selected experts, actual resident bytes, expert offload if any |
| Attention and sequence state | Full attention retains earlier keys and values. Sliding layers retain a bounded history. Hybrids may also maintain recurrent state. Latent attention can cache a compressed representation. | Layer mix, KV heads, dimensions, window size, latent width and actual cache implementation |
| Precision and runtime | Weight quantisation, cache precision, attention kernels, batch size, prompt chunking and vision loading affect different allocations. | Exact conversion, weight and KV formats, engine and client versions, text or vision, cache state, concurrency |

For background see the [MoE inference explanation](https://huggingface.co/blog/moe) and [cache strategies](https://huggingface.co/docs/transformers/en/kv_cache). The calculator uses the [pinned checkpoints](../macbench/study/checkpoints.json) and [MacBench implementation](../macbench/study/context.py). Other runtimes can store different tensors.

### Why a smaller model might win

For conventional full attention with equal key and value dimensions, KV bytes per token are approximately `2 × attention layers × KV heads × head dimension × bytes per element` for a single sequence. Count KV heads, which may be fewer than query heads. A 4-bit checkpoint can still have a 16-bit KV cache.

Consider two **hypothetical** 4 GiB checkpoints using FP16 cache with 128 values per head. With 32 full layers and 8 KV heads the cache alone is 4 GiB at 32K and 128 GiB at 1M. With 4 full layers and 2 KV heads it is 0.125 GiB and 4 GiB respectively, plus any other sequence state. Both have the same weight footprint. Only the latter looks plausible for 1M on this Mac, and it would still need a compatible model, enough temporary memory, acceptable latency and a successful recall test.

## The three checkpoints at 32K

Single text sequence, nominal FP16 cache, 4,096 positions reserved for output. **22.05 GiB** is an example from the earlier GLM preflight. It is held constant here to isolate model differences. Replace it with the current Mac reading when planning a run.

| Model | Text weights¹ | KV at 32K | Start threshold | Full prompt plan | Headroom at 22.05 GiB |
|---|---:|---:|---:|---:|---:|
| GLM-4.7-Flash | 15.70 | 1.65 | 19.35 | 26.20 | **−4.15** |
| Cascade 3 | 16.55 | 0.19 | 18.74 | 18.74 | +3.31 |
| Glimmer 1.5 | 14.59 | 0.48 | 18.59 | 18.59 | +3.46 |

¹ All memory values are GiB, rounded after calculation. Text weights are a file-based proxy. The start threshold and full prompt plan already include weights. Cascade and Glimmer have **uncalibrated** temporary memory allowances. Positive headroom is provisional. For GLM, the full estimate extrapolates from two server estimates, so the apparent precision is computational only.

- **GLM** uses routed experts and compressed latent attention. The cache estimate uses 47 layers × (512 latent + 64 rotary values) × 2 bytes per token. Near 18–20K input the server estimated 6.44–7.21 GiB for cache plus temporary buffers. Version 1.4.1 uses 384 KiB per uncached input token for that combined cost. At 28,672 input tokens this adds 10.50 GiB to the weight proxy. Do not add KV again.
- **Cascade** combines MoE, recurrent layers and six full attention layers. The latter use two KV heads of dimension 128. The KV column excludes fixed recurrent state. The planning reserve must cover that and other overhead.
- **Glimmer** has a dense text stack with 13 full and 39 sliding attention layers, each with two KV heads of dimension 128. Sliding layers retain up to 2,048 positions. Text-only sizing subtracts 3,843,691,520 bytes of skipped vision weights. A vision run needs its own measurements.

Version 1.4.1 adds 2 GiB to the text weights and full-window KV estimate, with a minimum 4 GiB above text weights for Glimmer. That minimum masks some KV growth at smaller windows. Admission also checks up to 8,192 uncached input tokens. The full estimate uses the larger of admission and the uncached prompt forecast. Passing admission only establishes room to start. A warning is recorded when the full forecast exceeds room. The runtime guard remains authoritative.

## What would it take to reach 1M?

MacBench labels 1,048,576 positions as 1M. Record 1,000,000 and other limits exactly when they differ.

| Checkpoint | Model declaration | Tokeniser declaration | 1M KV alone | 1M text plan |
|---|---:|---:|---:|---:|
| GLM | 202,752 | 128,000 | Unsupported | Unsupported |
| Cascade | 1,048,576 | 1,048,576 | 6.00 GiB | 24.55 GiB |
| Glimmer | 1,048,576 | 1,048,576 | 13.08 GiB | 29.67 GiB |

The [GLM model](https://huggingface.co/mlx-community/GLM-4.7-Flash-4bit/blob/main/config.json) and [tokeniser](https://huggingface.co/mlx-community/GLM-4.7-Flash-4bit/blob/main/tokenizer_config.json) declare different limits. MacBench uses the lower one and checks the live configuration on load. At 22.05 GiB, neither declared million-token model clears even the planning floor. Changing a configuration value cannot demonstrate usable capacity.

## Reproduce the estimate

```sh
./bin/macbench study context --tokens 16384 24576 32768 65536 128000 1048576 --available-gib 22.05
./bin/macbench study context --model glm --tokens 32768 --available-gib 22.05 --json
```

These commands compare plans offline. Ignore extrapolations outside model or tokeniser limits. Use the [run protocol](../studies/lite/context-notes.md) to distinguish a configured ceiling, a successful request, accurate recall and a correct coding outcome.
