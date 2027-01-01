# Field report: two Tesla P40 (GP102) in a KVM guest, coexistence mode, master + #545

Status: **`master` loads but cannot run CUDA on GP102 (FECS/ACR gap, self-diagnosed); #545 runs the full CUDA checklist clean. The card never leaves P8 under any load tested, including 99 % SM compute.** Written 2027-01-01 against `master` `3f19491c137b2bbf32e6da94cc3ec6cacc6b01ae` and #545 head `7b1470fa`. This complements the bare-metal dual-P40 report (`FIELD-REPORT-tesla-p40-dual-gp102.md`): this box is a VM without IOMMU, running the stock driver on the second card throughout.

All results are live-silicon runs on the machine described, except the offline gate. The runs were scripted and this report was written with an AI agent from the run logs. Corrections are welcome.

## Environment

- **GPUs:** 2× Tesla P40 (`10de:1b38`, VBIOS `86.02.23.00.00`), ECC Disabled, passive cooling.
  - `0000:04:00.0`: production card, on stock `nvidia.ko` 580.196.11 for the coexistence runs. It was off stock only during the full-takeover window needed for the `driver_bench` B capture (see that section), when stock `nvidia.ko` was unloaded so the two drivers were not loaded together; it went back to stock afterwards (see Rollback).
  - `0000:05:00.0`: test card, handed to `nvidia_rs` for the window.
- **Host:** KVM guest on Unraid 7.4.1; **no IOMMU groups exposed to the guest**, so no VFIO guest
and no nested passthrough. Coexistence mode per the #2127 checklist note.
- **OS:** Ubuntu 26.04 (forky/sid), kernel `7.0.0-56-generic`, Secure Boot off.
- **Toolchain:** rust `1.100.0` (repo-pinned), gcc 15.2, `make modules` clean.
- **Userspace:** stock 580.196.11 for the production card; `nvidia_rs` runs used
`tools/rmapi_namespace_launcher.py` with 580.178.04-matching userspace.
- **Stock baseline [O]:** GPU0 P0 1417 MHz SM / 3615 MHz mem, 89 °C, 158.8 W (inference load);
GPU1 P0 1303 MHz / 3615 MHz, 55 °C, 51.4 W idle-ish. Both cards healthy.

## Offline gate

`make modules` + `tools/check_kernel_module.py` (`passed: true`, `largest_stack` 1016) and the offline suite (fmt, clippy, `cargo test --workspace`, `audit-codegen`, `check_native_codegen.py`, `test_gate_cases.py`, `test_kernel_archive.py`): 8/8 PASS on both commits.

## Load (both branches)

`pci_target` only selects a probe candidate; it does not take a device away from stock NVIDIA. So the idle test card (`0000:05:00.0`) must be released from stock first. Do this only when nothing uses it; unbinding does not wait for clients. Leave `0000:04:00.0` bound to stock.

```sh
echo 0000:05:00.0 | sudo tee /sys/bus/pci/drivers/nvidia/unbind
```

```sh
sudo insmod kernel-open/nvidia_rs_dma_retention.ko   # REQUIRED first on master
sudo insmod kernel-open/nvidia_rs.ko pci_target=0000:05:00.0 runtime_engines=1 \
     driver_version=580.178.04
```

Check that the test card is now owned by `nvidia_rs`, before any userspace command:

```sh
basename "$(readlink /sys/bus/pci/devices/0000:05:00.0/driver)"   # must print nvidia_rs
```

If it prints anything else, or nothing, stop and do not open `/dev/nvidia*`.

On a revision that declares `gp107_pmu_runtime_clock_control`, pass it as a separate variant, not in the shared command above, for example `... driver_version=580.178.04 gp107_pmu_runtime_clock_control=0`. The parameter is not declared under `kernel-open/` at the commit this report covers, so it was not used in the shared load.

dmesg: `Rust PCI/DMA preparation complete; runtime engines armed for first open`. `tools/bind_dev_nodes.sh` was skipped (stock driver owns `/dev/nvidia*`); every userspace command was wrapped in the launcher.

## master `3f19491c`

- Loads clean; nodes `/dev/nvidia-rs-0000:05:00.0`, `-rmapi-ctl`, `-uvm`, `/dev/nvidia-rsctl`.
- `nvidia-smi` via launcher: `No devices were found` — NVML enumerates via
`/proc/driver/nvidia/gpus`, which `nvidia_rs` skips while stock owns the procfs tree (dmesg: `/proc/driver/nvidia already exists; skipping procfs tree`).
- `cuInit` → `rc=100`. Driver's own dmesg verdict:
`CUDA does not run on this GPU yet: ... the graphics controller FECS is not running and this driver does not start it (FECS CPUCTL 0x00000010, ACR did not run)`.
- Also logged: `Direct firmware load for nvidia-rs/580.178.04/gp10x.fw failed with error -2`
(hint names `tools/extract_gv100_firmware.py --family gp10x`), `x86 PAT WC unsupported or disabled`, and `rt RM_CONTROL cmd=0x205/0x216 status=0x1f`.

## #545 `7b1470fa`

- Adds `/dev/nvidia-rs-rmapi-gpu0`; **`--gpu-node 0=/dev/nvidia-rs-rmapi-gpu0` is required** —
with the default node `cuInit` returns rc=100 silently.
- `nvidia-smi` works through the launcher: `Tesla P40 ... 24576 MiB, P8, 544/405 MHz`.
- CUDA checklist, 3 fresh runs (live silicon): `device_count=1`, vram 24064 MiB (nvidia-smi
reports 24576), `ctx_create` 0.051/0.063/0.069 s, 64 MiB fill+verify `mismatches=0` every run.
- D2D 64 MiB × 50: **13.3 GB/s payload** (26.6 GB/s r+w), identical in all runs; sustained
2000 × 64 MiB in 10.1 s = 13.3 GB/s.

## The P8 pinning (the interesting part)

Under **every** load tested the card stayed `P8, 544 MHz SM / 405 MHz mem`:

1. Copy-engine D2D (10 s sustained): P8 throughout, 39 °C.
2. Genuine compute — sm_60 FMA-burn cubin (`ptxas`-compiled; PTX JIT is unsupported under
`nvidia_rs`, `cuModuleLoadData` rc=218), 256 blocks × 1024 threads, 280 launches / 15 s, `nvidia-smi` showing 99 % SM util: P8 throughout, 48→49 °C.
3. With `gp107_pmu_runtime_clock_control=1`: the card *opens* at P0 (1480/1251 MHz) but drops to
P8/405 the moment sustained compute starts and stays there; launch count identical to the `=0` run (279 vs 280).

So this is not "DMA not counted as load" — compute does not boost either, under either parameter value. Expected P0 mem is 3615 MHz; the 405 MHz floor fully explains the 13.3 GB/s D2D (vs 22–27 GB/s at P8 in the bare-metal report — that gap is unexplained and may be VBIOS- or board-related).

## driver_bench comparison (same GPU, same kernel, `--quick`, GPU idle)

A = stock 580.196.11 [O], B = #545 (live silicon): **14 better / 22 worse / 3 within noise / 9 unavailable.** Highlights: `init_us` 174 ms → 3.3 ms (0.019×); `vram_64_mib_alloc_us` 3.14 ms → 67.8 µs (0.022×); `vram_64_mib_first_touch_us` 355 µs → 100 ms (283×); `d2d_gbps` 0.004×; `pageable_h2d_gbps` 0.007×; `warm_context_create_us` 1.38×. The bandwidth/first-touch regressions are consistent with the P8/405 MHz floor above. Note: `driver_bench.py` refuses to run in coexistence mode — `loaded_module()` requires exactly one of {`nvidia`, `nvidia_rs`} in `/proc/modules` — so the B capture needed a full-takeover window.

## Rollback

Per INSTALL.md: unbind BDF from `nvidia_rs` → `rmmod nvidia_rs` (+ `nvidia_rs_dma_retention`) → rebind to stock. Clean both windows; production inference stack restored, both cards back at P0. Kernel 7.0 emits `WARNING: Flushing system-wide workqueues will be prohibited in near future` from `nv_rs_rmapi_node_exit` on unload (cosmetic so far).

## Checklist corrections found on this box

1. `nvidia_rs_dma_retention.ko` must be insmodded before `nvidia_rs.ko` on master
(`Unknown symbol nvdriver_pci_*` otherwise).
2. #545 needs `--gpu-node 0=/dev/nvidia-rs-rmapi-gpu0`; the default node fails `cuInit` silently.
3. `gp10x.fw` load fails (-2) yet CUDA passed on #545 — unclear whether it matters on GP102.
4. `driver_bench.py` cannot run in coexistence mode (single-active-driver check).
5. Unload requires the sysfs unbind first; `rmmod` alone reports "Module is in use" with no
open fds.
