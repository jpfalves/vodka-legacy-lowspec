import collections
import gzip
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import textwrap
import urllib.request
import zipfile

root = pathlib.Path(os.environ["LOWSPEC_PROBE_ROOT"])
report_path = pathlib.Path(os.environ["LOWSPEC_PROBE_REPORT"])
base = "e71f45ab581e2a6e4562e3dd4413ee72a29add5b"
legacy = "999b5fc01317b5707a6a39b80f1923bd3f9de746"
expected = "e89ff4acd5aa9f2ef1ec01fa97a94baba40411dbb10c20211395bb3898006fc4"
report = {
    "base": base, "legacy_wrapper": legacy,
    "wrapper": os.environ["LOWSPEC_WRAPPER_SHA"],
    "scope": "NoMesh scoped stage conversion and real mesh result propagation; finalization/runtime pending",
    "archive_sha256": expected,
    "modules": [],
    "mesh_integrated": False, "gameplay_verified": False,
    "executable_package": False, "final_v2": False,
}
def save():
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
save()
assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == base
archive = report_path.parent / "legacy092a-public-source.zip"
url = "https://github.com/cgz12345/vodka-legacy/releases/download/v0.9.2-a/vodka-legacy-v0.9.2-a-source.zip"
with urllib.request.urlopen(url, timeout=90) as response, archive.open("wb") as target:
    while chunk := response.read(1024 * 1024):
        target.write(chunk)
with archive.open("rb") as f:
    assert hashlib.file_digest(f, "sha256").hexdigest() == expected, "Public archive checksum mismatch"
# Adapt the five mesh resource handles together with DXIL binding
# metadata and stage the public barycentric GS. Keep all private
# source in the authorized disposable checkout.
abi = subprocess.run([sys.executable, str(pathlib.Path.cwd() / "tools/apply-lowspec090-mesh-shader-abi.py"),
                      "--source", str(root), "--legacy-zip", str(archive)],
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
if abi.returncode != 0:
    report["shader_abi_exit_code"] = abi.returncode
    save()
    raise SystemExit(abi.returncode)
report["shader_abi"] = json.loads(abi.stdout)
save()
wave = subprocess.run([sys.executable, str(pathlib.Path.cwd() / "tools/apply-lowspec090-mesh-wave.py"),
                       "--source", str(root)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
if wave.returncode != 0:
    report["physical_wave_stage_exit_code"] = wave.returncode
    # Accept only fixed error identifiers; never preserve raw
    # process output, private paths, tracebacks or source.
    allowed = {"host_blob_mismatch", "emit_blob_mismatch", "native_anchor_mismatch",
               "already_staged", "base_head_mismatch", "public_overlay_parts_missing",
               "public_overlay_digest_mismatch", "public_patch_digest_mismatch",
               "public_wave_predicate_mismatch", "public_host_getter_mismatch",
               "wave_module_predicate_mismatch", "stage_io_or_value_error"}
    try:
        code = json.loads(wave.stdout).get("code")
    except (ValueError, AttributeError):
        code = None
    report["physical_wave_stage_failure"] = code if isinstance(code, str) and code in allowed else "unknown"
    save()
    raise SystemExit(wave.returncode)
report["physical_wave_stage"] = json.loads(wave.stdout)
save()
# This standalone Rust module has no GPU/game dependency. Run the
# native hardware-choice regressions even while the full shader
# unit-test target still has unrelated unresolved translation scopes.
wave_test_exe = report_path.parent / "lowspec090-mesh-wave-tests.exe"
wave_compile = subprocess.run(["rustc", "--edition=2021", "--test", "--crate-name", "lowspec_mesh_wave",
                               str(root / "crates/larp-shader/src/emit/mesh_wave.rs"), "-o", str(wave_test_exe)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
report["physical_wave_test_compile"] = wave_compile.returncode
save()
if wave_compile.returncode:
    raise SystemExit(wave_compile.returncode)
wave_test = subprocess.run([str(wave_test_exe), "--test-threads=1"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
wave_count = re.search(r"test result: ok\. (\d+) passed; 0 failed", wave_test.stdout)
report["physical_wave_tests"] = {"exit_code": wave_test.returncode, "tests_passed": int(wave_count.group(1)) if wave_count else 0}
save()
if wave_test.returncode or report["physical_wave_tests"]["tests_passed"] != 2:
    raise SystemExit(1)
scopes = subprocess.run([sys.executable, str(pathlib.Path.cwd() / "tools/apply-lowspec090-mesh-scopes.py"),
                         "--source", str(root)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
if scopes.returncode != 0:
    report["mesh_scope_stage_exit_code"] = scopes.returncode
    save()
    raise SystemExit(scopes.returncode)
report["mesh_scope_stage"] = json.loads(scopes.stdout)
save()
core = subprocess.run([sys.executable, str(pathlib.Path.cwd() / "tools/apply-lowspec090-mesh-core.py"),
                       "--source", str(root)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
if core.returncode != 0:
    report["mesh_core_stage_exit_code"] = core.returncode
    save()
    raise SystemExit(core.returncode)
report["mesh_core_stage"] = json.loads(core.stdout)
save()
convert = subprocess.run([sys.executable, str(pathlib.Path.cwd() / "tools/apply-lowspec090-mesh-conversion.py"),
                          "--source", str(root)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
if convert.returncode != 0:
    report["mesh_conversion_stage_exit_code"] = convert.returncode
    save()
    raise SystemExit(convert.returncode)
report["mesh_conversion_stage"] = json.loads(convert.stdout)
save()
# Backport the real per-native-PSO first-bind guard from the public
# reference. Do not replace the initialized native FirstBind or
# introduce an unlocked/no-op stand-in.
first_bind_patch = pathlib.Path.cwd() / "tools/vodka092_candidate/mesh-native-pso-first-bind.patch"
patch = first_bind_patch.read_bytes()
if hashlib.sha256(patch).hexdigest() != "ff4532917396f4a262e544d2dd4e9e96a53f39acc01e72304131eff7aa493eef":
    patch = patch.replace(b"\r\n", b"\n")
assert hashlib.sha256(patch).hexdigest() == "ff4532917396f4a262e544d2dd4e9e96a53f39acc01e72304131eff7aa493eef"
pipeline_path = root / "crates/larp-gpu/src/pipeline/host.rs"
native = pipeline_path.read_bytes()
def git_blob(data):
    return hashlib.sha1(("blob %d" % len(data)).encode() + b"\0" + data).hexdigest()
if git_blob(native) != "45f3805f55433ac0776ac6c025a0c5999fafba26":
    native = native.replace(b"\r\n", b"\n")
assert git_blob(native) == "45f3805f55433ac0776ac6c025a0c5999fafba26"
section = [part for part in re.split(rb"(?m)(?=^diff --git )", patch)
           if part.startswith(b"diff --git a/crates/larp-gpu/src/pipeline/host.rs b/")]
assert len(section) == 1
hunks = [h for h in re.split(rb"(?m)(?=^@@ )", section[0])[1:]
         if b"+pub(crate) struct FirstBindSet {" in h]
assert len(hunks) == 1
addition = b"\n".join(line[1:] for line in hunks[0].splitlines() if line.startswith(b"+") and not line.startswith(b"+++"))
assert addition.count(b"struct FirstBindSet {") == 1
assert addition.count(b"fn first_bind_set_keeps_distinct_psos_and_deduplicates_aliases(") == 1
assert b"struct FirstBindSet {" not in native
adapted = native.rstrip(b"\r\n") + b"\n\n" + addition + b"\n"
pipeline_path.write_bytes(adapted)
report["first_bind_set"] = {
    "public_patch_sha256": hashlib.sha256(patch).hexdigest(),
    "adapted_pipeline_host_blob": git_blob(adapted),
    "guard_staged": True, "full_pipeline_wiring": False,
}
save()


def replace_once(data, before, after, label):
    if data.count(before) != 1:
        raise RuntimeError("Missing or ambiguous integration point: " + label)
    return data.replace(before, after, 1)


def stage_mesh_cache():
    # Apply only the codec and its regression to the matching preimage.
    # In particular, do not change the native cache keys or translation policy.
    path = "crates/larp-gpu/src/shader_cache.rs"
    dest = root / path
    data = dest.read_bytes().replace(b"\r\n", b"\n")
    assert git_blob(data) == "fb3c246b61c2bf52c4dfc5832efff640cbd3ab3b"
    folder = pathlib.Path("tools/vodka092_candidate")
    packed = b"".join((folder / f"legacy-overlay.patch.gz.{i:02}").read_bytes() for i in range(13))
    assert hashlib.sha256(packed).hexdigest() == "12544aea7f655f6275cbeb43bd6f0dc24921d2be5f392efe9a0864956c21181c"
    overlay = gzip.decompress(packed)
    assert hashlib.sha256(overlay).hexdigest() == "8c42606e4a0e7fd97db903914c4a2d73bed21c91eb654d3b8866f75d8fbeb1e8"
    sections = [s for s in re.split(rb"(?m)(?=^diff --git )", overlay)
                if s.startswith(b"diff --git a/" + path.encode() + b" b/")]
    assert len(sections) == 1
    wanted = {13, 1053, 1121, 1194, 1262, 1329, 1396, 1515, 1835}
    for hunk in re.split(rb"(?m)(?=^@@ )", sections[0])[1:]:
        start = int(re.match(rb"@@ -(\d+)", hunk)[1])
        if start not in wanted:
            continue
        lines = hunk.splitlines(keepends=True)[1:]
        before = b"".join(line[1:] for line in lines if line[:1] in (b" ", b"-"))
        after = b"".join(line[1:] for line in lines if line[:1] in (b" ", b"+"))
        data = replace_once(data, before, after, "cache " + str(start))
        wanted.remove(start)
    assert not wanted and b"fn mesh_metadata_uses_a_separate_authenticated_format(" in data
    dest.write_bytes(data)
    return {"staged": True, "native": "VSH5", "mesh": "VSH6", "adapted_blob": git_blob(data)}


def stage_mesh_host(reference, method):
    dest = root / "crates/larp-gpu/src/host.rs"
    raw = dest.read_bytes().replace(b"\r\n", b"\n")
    # Measured native host after the three pinned UAV and tracing methods.
    assert git_blob(raw) == "19eb03945aed20702c50b103e11e8af0a7308cd4"

    def insert(anchor, code, label, *, before=False):
        nonlocal raw
        block = code.encode()
        raw = replace_once(raw, anchor, block + anchor if before else anchor + block, label)

    # Copy the final implementations including the owner-aware HWM readback,
    # deferred OM changes, batch accounting and transitions back to COMMON.
    methods = ("mesh_emu_defer_om", "mesh_emu_push", "mesh_emu_flush_gen", "flush_mesh_emu",
               "mesh_batch_states", "mesh_emu_take_arena", "mesh_emu_take_hwm",
               "mesh_emu_take_indirect", "mesh_emu_take_slot_map", "mesh_emu_take_compact",
               "mesh_emu_common", "release_mesh_hwm_copy")
    bodies = []
    for name in methods:
        block = method(reference, name)
        if not block or impl_at(reference, block[0]).strip() != b"impl HostList {" or method(raw, name):
            raise RuntimeError("Unverified HostList method: " + name)
        bodies.append(reference[block[0]:block[3]])
    host_impl = b"impl HostList {\n"
    raw = replace_once(raw, host_impl, host_impl + b"\n\n".join(bodies) + b"\n\n", "HostList impl")
    insert(b"pub(crate) struct HostList {\n", """    close_trace: Mutex<(u64, std::collections::VecDeque<(u64, String)>)>,
    mesh_emu_holding: std::sync::atomic::AtomicBool,
    mesh_emu_used: std::sync::atomic::AtomicBool,
    mesh_emu_hwm_copy: std::sync::atomic::AtomicU8,
    mesh_emu_flush_gen: std::sync::atomic::AtomicU32,
""", "recording fields")
    insert(b"Ok(HostList {\n", """                close_trace: Mutex::default(),
                mesh_emu_holding: std::sync::atomic::AtomicBool::new(false),
                mesh_emu_used: std::sync::atomic::AtomicBool::new(false),
                mesh_emu_hwm_copy: std::sync::atomic::AtomicU8::new(u8::MAX),
                mesh_emu_flush_gen: std::sync::atomic::AtomicU32::new(0),
""", "recording initializer")
    # Derive the types from the same version as the methods. Require the
    # native exhaustive clear pattern to account for each new field.
    fields = ("arena_srv", "arena_ind_arg", "arena_idx", "arena_cursor", "hwm_uav",
              "ind_arg", "map_srv", "compact_read", "batch", "batch_mask", "om_tail")
    definitions, bindings, resets = [], [], []
    for key in fields:
        field = "mesh_emu_" + key
        declaration = re.findall(rb"(?m)^    " + field.encode() + rb":[^\n]+,$", reference)
        if len(declaration) != 1:
            raise RuntimeError("Unverified Deferred field: " + field)
        definitions.append(declaration[0].decode() + "\n")
        bindings.append(f"            {field},\n")
        if key in ("batch", "om_tail"):
            resets.append(f"        {field}.clear();\n")
        else:
            value = "false" if key == "hwm_uav" else "0"
            resets.append(f"        *{field} = {value};\n")
    insert(b"struct Deferred {\n", "".join(definitions), "deferred fields")
    insert(b"        let Deferred {\n", "".join(bindings), "deferred bindings")
    start = raw.index(b"        let Deferred {\n")
    end = raw.index(b"} = self;\n", start, start + 2200) + len(b"} = self;\n")
    raw = raw[:end] + "".join(resets).encode() + raw[end:]
    insert(b"    fn prepare_close(&self) {\n        self.flush_pending_barriers();\n",
           "        self.flush_mesh_emu();\n        self.mesh_emu_common();\n", "close ordering")
    insert(b"        if let Err(e) = unsafe { self.list.Close() } {\n", """            let trace = self.close_trace.lock().unwrap_or_else(|e| e.into_inner());
            for (index, op) in &trace.1 {
                tracing::error!(list = self.id(), event = *index, operation = %op, "close trace");
            }
            drop(trace);
""", "failed close")
    insert(b"impl Drop for HostList {\n    fn drop(&mut self) {\n        self.finish_pending_close();\n",
           "        self.release_mesh_hwm_copy();\n", "release on drop")
    insert(b"        self._alive.used();\n        self.id.store(fresh_id(), Ordering::Relaxed);\n", """        self.release_mesh_hwm_copy();
        if Self::close_trace_enabled() {
            *self.close_trace.lock().unwrap_or_else(|e| e.into_inner()) = Default::default();
        }
        self.mesh_emu_used.store(false, Ordering::Relaxed);
        self.mesh_emu_holding.store(false, Ordering::Relaxed);
        self.mesh_emu_flush_gen.store(0, Ordering::Relaxed);
""", "release before recording ID changes", before=True)

    # Serialize shared arenas across queues and identify each copy by the
    # recording and the queue that owns its fence, including synchronous runs.
    insert(b"pub(crate) struct Host {\n", "    mesh_emu_fence: [std::sync::atomic::AtomicU64; 2],\n", "mesh fences")
    insert(b"            signalled: [const { std::sync::atomic::AtomicU64::new(0) }; 2],\n",
           "            mesh_emu_fence: [const { std::sync::atomic::AtomicU64::new(0) }; 2],\n", "fence init")
    insert(b"            crate::submitzones::to(crate::submitzones::Place::Execute);\n", """            let mesh_emu_used = runs.iter().any(|r| r.mesh_emu_used.load(Ordering::Relaxed));
            if mesh_emu_used {
                let other = crate::queues::other(queue);
                self.order(queue, self.mesh_emu_fence[other].load(Ordering::Relaxed), crate::queues::WHY_SHARED);
            }
""", "wait on shared arena", before=True)
    ownership = """            if let Some(bufs) = crate::mesh_emu::buffers() {
                for run in runs {
                    let slot = run.mesh_emu_hwm_copy.load(Ordering::Relaxed);
                    if slot != u8::MAX {
                        bufs.mark_hwm_copied(slot, run.id(), queue, fence);
                    }
                }
                bufs.poll_hwm(|owner_queue| self.completed_fence(owner_queue));
            }
"""
    insert(b"            self.card_sent_at(queue, fence);\n", """            if mesh_emu_used {
                self.mesh_emu_fence[queue].store(fence, Ordering::Relaxed);
""" + textwrap.indent(ownership, "    ") + "            }\n", "async readback", before=True)
    insert(b"        submitting(3, runs.len());\n", """        if runs.iter().any(|r| r.mesh_emu_used.load(Ordering::Relaxed)) {
            let queue = crate::queues::GRAPHICS;
            let fence = self.signalled[queue].load(Ordering::Acquire);
""" + ownership + "        }\n", "sync readback", before=True)
    insert(b"            self.adaptive_wait_us += h_us[HITCH_ADAPTIVE_WAIT];\n",
           "            crate::benchmark::record(hwnd.0 as usize, now, now.saturating_duration_since(before), h_us);\n",
           "native frame counters")
    raw += b"""
#[cfg(test)]
#[test]
fn lowspec_mesh_deferred_fresh_after_clear() {
    let mut d = Deferred::default();
    d.mesh_emu_arena_srv = 3;
    d.mesh_emu_arena_ind_arg = 2;
    d.mesh_emu_arena_idx = 1;
    d.mesh_emu_arena_cursor = 4096;
    d.mesh_emu_hwm_uav = true;
    d.mesh_emu_ind_arg = 1 << 63;
    d.mesh_emu_map_srv = 8;
    d.mesh_emu_compact_read = 32;
    d.mesh_emu_batch_mask = 1 << 63;
    d.mesh_emu_om_tail.push(crate::mesh_emu::OmChange::StencilRef(7));
    let _ = d.clear();
    assert_eq!(d.mesh_emu_arena_srv | d.mesh_emu_arena_ind_arg, 0);
    assert_eq!((d.mesh_emu_arena_idx, d.mesh_emu_arena_cursor), (0, 0));
    assert!(!d.mesh_emu_hwm_uav);
    assert_eq!(d.mesh_emu_ind_arg | d.mesh_emu_map_srv | d.mesh_emu_compact_read | d.mesh_emu_batch_mask, 0);
    assert!(d.mesh_emu_batch.is_empty() && d.mesh_emu_om_tail.is_empty());
}
"""
    dest.write_bytes(raw)
    return {"staged": True, "methods": list(methods), "adapted_blob": git_blob(raw)}


pairs = (
    ("crates/larp-gpu/src/mesh_emu.rs", "crates/larp-gpu/src/lib.rs"),
    ("crates/larp-shader/src/emit/mesh_emu.rs", "crates/larp-shader/src/emit/mod.rs"),
)
public = {"crates/larp-shader/src/emit/bary_gs.rs": (root / "crates/larp-shader/src/emit/bary_gs.rs").read_text(encoding="utf-8")}
with zipfile.ZipFile(archive) as z:
    names = set(z.namelist())
    anchor = "crates/larp-gpu/src/lib.rs"
    roots = [n[:-len(anchor)] for n in names if n.endswith(anchor)]
    assert len(roots) == 1, "Ambiguous archive root"
    prefix = roots[0]
    # Fix the two public mesh-test errors: the real finalization
    # method must return the Dxil module before serialization.
    # Keep the native finalizer body; reuse only the reference
    # method signature and serialization wrapper. Fail closed
    # if the two implementations do not share this boundary.
    def method(data, name):
        pat = (rb"(?m)^    (?:pub(?:\([^\n)]*\))? )?(?:unsafe )?fn " + name.encode()
               + rb"\s*\([^{}]*?\)[^{}]*?\{[ \t]*\n")
        matches = list(re.finditer(pat, data))
        if len(matches) != 1:
            return None
        start = matches[0]
        end = re.search(rb"(?m)^    \}[ \t]*\r?$", data[start.end():])
        if not end:
            return None
        return (start.start(), start.end(), start.end() + end.start(),
                start.end() + end.end())
    shader_rel = "crates/larp-shader/src/emit/shader.rs"
    shader_path = root / shader_rel
    native_shader = shader_path.read_bytes().replace(b"\r\n", b"\n")
    legacy_shader = z.read(prefix + shader_rel).replace(b"\r\n", b"\n")
    nf = method(native_shader, "finish")
    pf = method(legacy_shader, "finish")
    pm = method(legacy_shader, "finish_module")
    if nf and pm and not method(native_shader, "finish_module"):
        # The native finalizer already constructs the real bitcode module
        # before serializing it into a DXIL container. Expose that identical
        # module to the public tests; do not import unrelated heap workarounds
        # or change native runtime finalization.
        body = native_shader[nf[1]:nf[2]]
        cut = list(re.finditer(rb"(?m)^[ \t]*let\s+bitcode\s*=\s*self\.m\.write\([^;]*\);[ \t]*$", body))
        header = legacy_shader[pm[0]:pm[1]]
        header = re.sub(rb"\bfn finish_module\(\s*self\s*\)", b"fn finish_module(mut self)", header)
        header_ok = bool(re.search(rb"fn finish_module\s*\(\s*mut self\s*\)\s*->", header))
        if len(cut) == 1 and header_ok:
            prefix_body = body[:cut[0].start()]
            helper = header + prefix_body + b"        self.m\n" + native_shader[nf[2]:nf[3]]
            result = native_shader[:nf[3]] + b"\n\n    #[cfg(test)]\n" + helper + native_shader[nf[3]:]
            assert result[nf[0]:nf[3]] == native_shader[nf[0]:nf[3]]
            shader_path.write_bytes(result)
            report["shader_finalization"] = {"native_module_test_helper_staged": True,
                "native_finish_preserved": True, "adapted_blob": git_blob(result)}
        else:
            report["shader_finalization"] = {"native_module_test_helper_staged": False,
                "serialization_cut_count": len(cut), "header_ok": header_ok}
    else:
        report["shader_finalization"] = {"native_module_test_helper_staged": False, "reason": "method_anchor_mismatch"}
    # Locate actual public methods even if they are implemented in another
    # GPU module. Only insert them into their matching native impl; do not
    # fabricate state, ignore synchronization, or replace barriers.
    def impl_at(data, pos):
        found = list(re.finditer(rb"(?m)^impl[^\n{]*\{[ \t]*\n", data[:pos]))
        return found[-1][0] if found else None
    def port_gpu_method(name):
        found = []
        for member in sorted(names):
            if member.startswith(prefix + "crates/larp-gpu/src/") and member.endswith(".rs"):
                data = z.read(member).replace(b"\r\n", b"\n")
                block = method(data, name)
                if block:
                    found.append((member[len(prefix):], data, block))
        receipt = {"staged": False, "public_definitions": len(found)}
        if len(found) != 1:
            return receipt
        rel, reference, block = found[0]
        receipt["public_module"] = rel
        dest = root / rel
        if not dest.is_file():
            receipt["reason"] = "native_module_missing"
            return receipt
        raw = dest.read_bytes().replace(b"\r\n", b"\n")
        owner = impl_at(reference, block[0])
        if not owner or method(raw, name):
            receipt["reason"] = "impl_not_found_or_existing_method"
            return receipt
        matches = [m[0] for m in re.finditer(rb"(?m)^impl[^\n{]*\{[ \t]*\n", raw)
                   if re.sub(rb"\s+", b"", m[0]) == re.sub(rb"\s+", b"", owner)]
        definition = reference[block[0]:block[3]] + b"\n"
        assert b"todo!" not in definition and b"unimplemented!" not in definition
        if len(matches) == 1:
            result = raw.replace(matches[0], matches[0] + definition + b"\n", 1)
        elif name == "uav_buffer_now" and matches:
            # Multiple inherent blocks of Host are legitimate. Anchor the
            # new method to the uniquely identified native sibling allocator,
            # and verify that both public and native impl types match.
            sibling = method(raw, "uav_buffer")
            sibling_owner = impl_at(raw, sibling[0]) if sibling else None
            if not sibling_owner or re.sub(rb"\s+", b"", sibling_owner) != re.sub(rb"\s+", b"", owner):
                receipt["reason"] = "native_allocator_sibling_not_verified"
                return receipt
            end = sibling[3]
            result = raw[:end] + b"\n\n" + definition + raw[end:]
            receipt["anchor"] = "uav_buffer"
        else:
            receipt["reason"] = "native_impl_not_unique"
            receipt["matching_impls"] = len(matches)
            return receipt
        dest.write_bytes(result)
        receipt.update({"staged": True, "public_method_sha256": hashlib.sha256(definition).hexdigest(),
                        "adapted_blob": git_blob(result)})
        return receipt
    report["immediate_uav_barrier"] = port_gpu_method("uav_buffer_now")
    report["mesh_close_trace"] = port_gpu_method("trace_close")
    report["mesh_close_trace_enabled"] = port_gpu_method("close_trace_enabled")
    report["mesh_cache_metadata"] = stage_mesh_cache()
    reference_host = z.read(prefix + "crates/larp-gpu/src/host.rs").replace(b"\r\n", b"\n")
    report["mesh_recording"] = stage_mesh_host(reference_host, method)
    save()
    # The actual layout regressions also require the public DXIL
    # output-store inspection method. Locate its pinned implementation
    # and add it to the same native impl, never weakening the assertions.
    inspect_name = "store_output_calls_in_block"
    definitions = []
    for member in sorted(names):
        if member.startswith(prefix + "crates/") and member.endswith(".rs"):
            data = z.read(member).replace(b"\r\n", b"\n")
            block = method(data, inspect_name)
            if block:
                definitions.append((member[len(prefix):], data, block))
    report["public_store_output_inspector"] = {"staged": False, "definitions": len(definitions)}
    if len(definitions) == 1:
        rel, reference, block = definitions[0]
        dest = root / rel
        if dest.is_file():
            raw = dest.read_bytes().replace(b"\r\n", b"\n")
            impls = list(re.finditer(rb"(?m)^impl[^\n{]*\{[ \t]*\n", reference[:block[0]]))
            if impls and not method(raw, inspect_name):
                decl = impls[-1][0]
                if raw.count(decl) == 1:
                    # Preserve direct public method attributes (including
                    # feature gates) rather than invent a runtime fallback.
                    start = block[0]
                    preceding = reference[:start].splitlines(keepends=True)
                    for line in reversed(preceding):
                        if re.fullmatch(rb"    #\[[^\n]+\]\n", line):
                            start -= len(line)
                        else:
                            break
                    definition = reference[start:block[3]] + b"\n"
                    result = raw.replace(decl, decl + definition + b"\n", 1)
                    dest.write_bytes(result)
                    report["public_store_output_inspector"] = {"staged": True,
                        "module": rel, "public_method_sha256": hashlib.sha256(definition).hexdigest(),
                        "adapted_blob": git_blob(result)}
    # Fix the missing HostShader field on the native DXIL-only
    # replacement path. It cannot synthesize mesh output metadata:
    # require the public reference to declare this exact None.
    replacement_rel = "crates/larp-gpu/src/shader_replace.rs"
    replacement = root / replacement_rel
    native_replace = replacement.read_bytes().replace(b"\r\n", b"\n")
    legacy_replace = z.read(prefix + replacement_rel).replace(b"\r\n", b"\n")
    assert git_blob(native_replace) == "6eed7dd8d2ebd45ba85423f133d7b4f1248b23c7"
    def replacement_window(data):
        found = list(re.finditer(rb"(?m)^\s*(?:pub(?:\([^\n)]*\))?\s+)?fn without_translation\(", data))
        if len(found) != 1:
            return None
        # The literal is in this function before the next declaration.
        start = found[0].end()
        following = re.search(rb"(?m)^\s*(?:pub(?:\([^\n)]*\))?\s+)?fn [A-Za-z_]\w*\(", data[start:])
        end = start + following.start() if following else len(data)
        return start, end
    nw = replacement_window(native_replace)
    pw = replacement_window(legacy_replace)
    if nw and pw:
        original = native_replace[nw[0]:nw[1]]
        public_replacement = legacy_replace[pw[0]:pw[1]]
        literal = rb"(?m)(\bHostShader\s*\{\r?\n)([ \t]+)(stage\s*:)"
        if (len(re.findall(literal, original)) == 1
                and re.search(rb"\bmesh_emu\s*:\s*None\b", public_replacement)
                and not re.search(rb"\bmesh_emu\s*:", original)):
            corrected = re.sub(literal, lambda m: m[1] + m[2] + b"mesh_emu: None,\n" + m[2] + m[3],
                               original, count=1)
            result = native_replace[:nw[0]] + corrected + native_replace[nw[1]:]
            replacement.write_bytes(result)
            report["shader_replace_mesh_metadata"] = {"staged": True, "adapted_blob": git_blob(result)}
        else:
            report["shader_replace_mesh_metadata"] = {"staged": False, "reason": "public_literal_mismatch"}
    else:
        report["shader_replace_mesh_metadata"] = {"staged": False, "reason": "function_anchor_mismatch"}
    # GPU-feature build revealed the exact missing field in the existing
    # native fallback shader constructor. Reference confirms that this
    # pre-existing non-emulated fallback has no mesh output metadata.
    host_rel = "crates/larp-shader/src/emit/host.rs"
    host_path = root / host_rel
    native_host = host_path.read_bytes().replace(b"\r\n", b"\n")
    public_host = z.read(prefix + host_rel).replace(b"\r\n", b"\n")
    assert git_blob(native_host) == "e5248dbc614d88e701776a6ec1ea53a40746a584"
    def stub_section(data):
        found = list(re.finditer(rb"(?m)^\s*(?:pub(?:\([^\n)]*\))?\s+)?fn stub\(", data))
        if len(found) != 1:
            return None
        start = found[0].end()
        following = re.search(rb"(?m)^\s*(?:pub(?:\([^\n)]*\))?\s+)?fn [A-Za-z_]\w*\(", data[start:])
        return start, start + following.start() if following else len(data)
    ns = stub_section(native_host)
    ps = stub_section(public_host)
    assert ns and ps, "Pinned fallback shader function must be unique"
    old = native_host[ns[0]:ns[1]]
    verified = public_host[ps[0]:ps[1]]
    literal = rb"(?m)(\bHostShader\s*\{\n)([ \t]+)(stage\s*:)"
    assert len(re.findall(literal, old)) == 1
    assert re.search(rb"\bmesh_emu\s*:\s*None\b", verified), "Public fallback shader metadata differs"
    assert not re.search(rb"\bmesh_emu\s*:", old)
    corrected = re.sub(literal, lambda m: m[1] + m[2] + b"mesh_emu: None,\n" + m[2] + m[3], old, count=1)
    result = native_host[:ns[0]] + corrected + native_host[ns[1]:]
    host_path.write_bytes(result)
    report["host_shader_stub_metadata"] = {"staged": True, "adapted_blob": git_blob(result)}
    save()
    for module, parent in pairs:
        assert prefix + module in names and prefix + parent in names, "Missing public mesh module"
        dest = root / module
        assert not dest.exists(), "Unexpected native mesh module; manual review required"
        before = (root / parent).read_bytes()
        decl = rb"(?m)^[ \t]*(?:pub(?:\([^\n)]*\))?[ \t]+)?mod[ \t]+mesh_emu[ \t]*;[ \t]*\r?$"
        assert not re.search(decl, before), "Existing declaration requires manual review"
        declarations = re.findall(decl, z.read(prefix + parent))
        assert len(declarations) == 1, "Public mesh declaration missing or ambiguous"
        data = z.read(prefix + module)
        dest.write_bytes(data)
        (root / parent).write_bytes(before.rstrip(b"\r\n") + b"\n" + declarations[0].strip() + b"\n")
        public[module] = data.decode("utf-8")
        report["modules"].append({"path": module, "sha256": hashlib.sha256(data).hexdigest()})
    # The prior check reached GPU code but failed on the two missing
    # mesh child modules and on the benchmark dependency. Take their
    # actual implementations from the same verified final archive;
    # never stub recording, resource tracking, or statistics.
    gpu_parent = "crates/larp-gpu/src/lib.rs"
    mesh_parent = "crates/larp-gpu/src/mesh_emu.rs"
    shader_parent = "crates/larp-shader/src/emit/mod.rs"
    children = (
        ("crates/larp-gpu/src/mesh_emu/record.rs", mesh_parent, "record", False),
        ("crates/larp-gpu/src/mesh_emu/hwm.rs", mesh_parent, "hwm", False),
        ("crates/larp-gpu/src/benchmark.rs", gpu_parent, "benchmark", True),
    )
    for module, parent, name, insert_decl in children:
        # Rust also accepts a directory module. Resolve exactly one
        # canonical source path in the verified archive.
        candidates = [p for p in (module, module[:-3] + "/mod.rs") if prefix + p in names]
        assert len(candidates) == 1 and prefix + parent in names, "Missing or ambiguous measured dependency"
        module = candidates[0]
        dest = root / module
        assert not dest.exists(), "Existing dependency requires manual review"
        decl = (rb"(?m)^[ \t]*(?:pub(?:\([^\n)]*\))?[ \t]+)?mod[ \t]+"
                + name.encode() + rb"[ \t]*;[ \t]*\r?$")
        declarations = re.findall(decl, z.read(prefix + parent))
        assert len(declarations) == 1, "Public dependency declaration missing or ambiguous"
        before = (root / parent).read_bytes()
        if insert_decl:
            assert not re.search(decl, before), "Existing declaration requires manual review"
            (root / parent).write_bytes(before.rstrip(b"\r\n") + b"\n" + declarations[0].strip() + b"\n")
        else:
            assert len(re.findall(decl, before)) == 1, "Staged parent declaration mismatch"
        data = z.read(prefix + module)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        public[module] = data.decode("utf-8")
        report["modules"].append({"path": module, "sha256": hashlib.sha256(data).hexdigest()})
    # GPU references the public shader output ABI type. Export the
    # real type; do not introduce a parallel or placeholder ABI.
    upstream = z.read(prefix + shader_parent)
    upstream_exports = re.search(rb"\bpub\s+use\s+mesh_emu::\{([^}]*)\}", upstream)
    assert upstream_exports, "Public mesh ABI export missing"
    symbols = (b"MeshEmu", b"MeshOutput", b"INDIRECT_SLOT_MAP_FLAG", b"mesh_position_guard_enabled",
               b"unpack_vertex_shader", b"unpack_vertex_shader_indexed")
    for symbol in symbols:
        assert re.search(rb"\b" + symbol + rb"\b", upstream_exports.group(1)), "Public mesh ABI symbol missing"
    parent = root / shader_parent
    before = parent.read_bytes()
    assert not re.search(rb"\bpub\s+use\s+mesh_emu::[^;]*\bMeshEmu\b", before), "Existing MeshEmu export"
    exports = b"pub use mesh_emu::{" + b", ".join(symbols) + b"};\n"
    if not re.search(rb"\bpub use shader::[^;]*\bMESH_EMU_SPACE\b", before):
        assert re.search(rb"\bpub use shader::[^;]*\bMESH_EMU_SPACE\b", upstream)
        exports += b"pub use shader::MESH_EMU_SPACE;\n"
    parent.write_bytes(before.rstrip(b"\r\n") + b"\n" + exports)
    report["mesh_emu_export"] = True

    # The older host's last timer is adaptive wait. Pass its actual array
    # to record() so the compiler enforces the width, without a phantom timer.
    bench = root / "crates/larp-gpu/src/benchmark.rs"
    data = replace_once(bench.read_bytes(), b"crate::host::HITCH_FG_PRESENT + 1",
                        b"crate::host::HITCH_ADAPTIVE_WAIT + 1", "benchmark length")
    bench.write_bytes(data)
    report["benchmark_native_blob"] = git_blob(data)

    # Only the three non-mesh test fixtures still lack the ABI field.
    # Production decoding above uses the actual serialized layout.
    fixtures = {"pipeline.rs": "host_shader", "pipeline/host.rs": "binding_stage",
                "shader_replace.rs": "a_typed_uav_binds_only_at_a_declared_table_uav"}
    for path, name in fixtures.items():
        target = root / "crates/larp-gpu/src" / path
        data = target.read_bytes().replace(b"\r\n", b"\n")
        matches = list(re.finditer(rb"\bHostShader\s*\{\n([ \t]+)(?=stage\s*:)", data))
        assert len(matches) == 1, "Ambiguous non-mesh fixture: " + name
        m = matches[0]
        previous = data[:m.start()]
        assert b"#[cfg(test)]" in previous
        assert re.findall(rb"\bfn\s+(\w+)\s*\(", previous)[-1] == name.encode()
        target.write_bytes(data[:m.end()] + b"mesh_emu: None,\n" + m[1] + data[m.end():])
    report["nonmesh_test_fixtures"] = list(fixtures.values())
    # Recognize symbols only from pinned public counterparts.
    # No private source or rendered compiler message is exported.
    for known in (
        "crates/larp-gpu/src/draw.rs", "crates/larp-gpu/src/host.rs",
        "crates/larp-gpu/src/shader.rs", "crates/larp-gpu/src/lib.rs",
        "crates/larp-gpu/src/cardmem.rs", "crates/larp-gpu/src/descriptor/stage.rs",
        "crates/larp-gpu/src/resource.rs", "crates/larp-gpu/src/pipeline.rs",
        "crates/larp-gpu/src/shader_replace.rs", "crates/larp-gpu/src/shader_cache.rs",
        "crates/larp-gpu/src/halves.rs", "crates/larp-gpu/src/pipeline/inline_v2.rs",
        "crates/larp-gpu/src/pipeline/evidence.rs",
        "crates/larp-gpu/src/pipeline/host.rs",
        "crates/larp-shader/src/lib.rs", "crates/larp-shader/src/emit/mod.rs",
    ):
        if prefix + known in names:
            public[known] = z.read(prefix + known).decode("utf-8")
    for member in sorted(names):
        if member.startswith((prefix + "crates/", prefix + "apps/")) and member.endswith(".rs"):
            known = member[len(prefix):]
            if known not in public:
                public[known] = z.read(member).decode("utf-8")
save()
# For the adapted native lowerer, recognize only selected public
# Legacy mesh identifiers, never raw diagnostics or source snippets.
public["crates/larp-shader/src/emit/lower.rs"] = (
    "mesh_emu MeshEmuState MeshEmuVals VsState MeshOutputMask UnpackOutput "
    "compact_mesh_group_bytes corner_index_mask INDIRECT_SLOT_MAP_FLAG OutputSource "
    "mesh_emu_init mesh_vs_init store_vs_outputs mesh_emu_vals mesh_ib_first_vertex "
    "mesh_ib_store mesh_emu_prologue mesh_emu_clear_record combine_guards "
    "emit_indices_emu store_mesh_emu_outputs emu_srv_handle emu_srv1_handle "
    "emu_uav_handle emu_uav1_handle emu_cbv_handle is_mesh mesh_thread "
    "MESH_VS_INDEXED MESH_FUSED_INDEX MESH_INDEX_ONLY MESH_DEPTH_PACK MESH_OUTPUT_MASK"
)
public["crates/larp-shader/src/emit/shader.rs"] = public.get("crates/larp-shader/src/emit/shader.rs", "") + (
    "vertex_lanes refused vertex_refusal uses_lds wave32_on_64 wave_ballot wave32_op "
    "raw_op physical_half upper_half dxil_wave_size finish_module host_threads record recording"
)
public["crates/larp-shader/src/emit/mod.rs"] = "HostShader MeshEmu MeshOutput mesh_emu"
# Never echo rendered diagnostics: they can contain private source.
def measure(cmd):
    counts = collections.Counter()
    errors = []
    tests_passed = 0
    with subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True, encoding="utf-8", errors="replace") as proc:
        for line in proc.stdout:
            summary = re.search(r"test result: ok\. (\d+) passed; 0 failed", line)
            if summary:
                tests_passed = int(summary.group(1))
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if item.get("reason") != "compiler-message":
                continue
            msg = item["message"]
            if msg.get("level") != "error":
                continue
            code = (msg.get("code") or {}).get("code") or "uncoded"
            counts[code] += 1
            for span in msg.get("spans", []):
                if not span.get("is_primary"):
                    continue
                path = span.get("file_name", "").replace(chr(92), "/")
                match = next((p for p in public if path == p or path.endswith("/" + p)), None)
                ids = re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", msg.get("message", ""))
                if match:
                    symbols = sorted({s for s in ids
                                      if re.search(r"\b" + re.escape(s) + r"\b", public[match])})
                    errors.append({"module": match, "line": span.get("line_start"),
                                   "code": code, "public_identifiers": symbols})
                else:
                    # Identify non-public spans without exposing their paths.
                    parts = re.search(r"(?:^|/)((?:crates|apps)/[^:]+\.rs)$", path)
                    rel = parts[1] if parts else path
                    safe_ids = sorted({s for s in ids if s in {
                        "HostShader", "MeshEmu", "MeshOutput", "Lowered", "Shader",
                        "mesh_emu", "finish_module", "first_bind", "HostPipeline",
                        "FirstBindSet", "Built", "first_bind_set",
                    }})
                    errors.append({"path_sha256": hashlib.sha256(rel.encode()).hexdigest(),
                                   "line": span.get("line_start"), "code": code,
                                   "public_identifiers": safe_ids})
        rc = proc.wait()
    return {"cargo_exit_code": rc, "error_counts": dict(counts),
            "public_module_errors": errors[:200], "public_module_errors_total": len(errors),
            "tests_passed": tests_passed}

shader = measure(["cargo", "check", "--locked", "-p", "larp-shader", "--lib", "--message-format=json"])
report["shader_check"] = shader
save()
if shader["cargo_exit_code"] == 0:
    test = measure(["cargo", "test", "--locked", "-p", "larp-shader", "--lib",
                    "--message-format=json", "group_bytes_layout_is_consistent", "--", "--test-threads=1"])
    report["shader_layout_test"] = test
    save()
    if test["cargo_exit_code"] == 0:
        scope_test = measure(["cargo", "test", "--locked", "-p", "larp-shader", "--lib",
                              "--message-format=json", "mesh_scope_restoration_after_unwind",
                              "--", "--test-threads=1"])
        report["mesh_scope_test"] = scope_test
        save()
    gpu = measure(["cargo", "check", "--locked", "-p", "larp-gpu", "--lib", "--message-format=json"])
    report["gpu_check"] = gpu
    if gpu["cargo_exit_code"] == 0:
        record_tests = {}
        for case in ("wide_fast_cap_preserves_all_groups_and_does_not_extend_coverage",
                     "wide_fast_allocation_preserves_coverage_at_capacity_boundaries",
                     "prep_root_replay_across_pipeline_switches",
                     "first_bind_set_keeps_distinct_psos_and_deduplicates_aliases",
                     "mesh_metadata_uses_a_separate_authenticated_format",
                     "a_shader_with_promoted_bindings_round_trips",
                     "lowspec_mesh_deferred_fresh_after_clear",
                     "mesh_flush_reason_is_exclusive_and_preserves_original_trigger",
                     "om_change_laziness_and_inline_spill_preserve_order",
                     "hwm_only_for_actual_fast_indirect_preparations",
                     "two_recorded_but_unsent_copies_cannot_share_a_destination",
                     "waits_for_actual_queue_and_rejects_device_removed",
                     "duplicate_list_receipt_preserves_last_signal"):
            record_tests[case] = measure(["cargo", "test", "--locked", "-p", "larp-gpu", "--lib",
                                          "--message-format=json", case, "--", "--test-threads=1"])
            # All filters compile the same test binary. A compiler failure
            # is fatal for the suite. Runtime failures still run every case.
            if record_tests[case]["error_counts"]:
                break
        report["gpu_record_tests"] = record_tests
        save()
    rc = gpu["cargo_exit_code"] or test["cargo_exit_code"] or (0 if test["tests_passed"] == 1 else 1)
    if not rc and any(v["cargo_exit_code"] != 0 or v["tests_passed"] != 1
                      for v in report.get("gpu_record_tests", {}).values()):
        rc = 1
    if not rc and (report.get("mesh_scope_test", {}).get("cargo_exit_code") != 0
                   or report.get("mesh_scope_test", {}).get("tests_passed") != 1):
        rc = 1
else:
    rc = shader["cargo_exit_code"]
report["cargo_exit_code"] = rc
report["probe_compiles"] = rc == 0
save()
print(json.dumps({"cargo_exit_code": rc,
                  "shader_check": shader["error_counts"],
                  "shader_layout_test": report.get("shader_layout_test", {}).get("tests_passed"),
                  "gpu_check": report.get("gpu_check", {}).get("error_counts"),
                  "mesh_integrated": False, "executable_package": False}))
# Print sanitized receipt fields only, not raw compiler output.
print(json.dumps({"shader_finalization": report.get("shader_finalization"),
                  "shader_replace_mesh_metadata": report.get("shader_replace_mesh_metadata"),
                  "host_shader_stub_metadata": report.get("host_shader_stub_metadata"),
                  "public_store_output_inspector": report.get("public_store_output_inspector"),
                  "immediate_uav_barrier": report.get("immediate_uav_barrier"),
                  "mesh_close_trace": report.get("mesh_close_trace"),
                  "mesh_close_trace_enabled": report.get("mesh_close_trace_enabled"),
                  "mesh_cache_metadata": report.get("mesh_cache_metadata"),
                  "mesh_recording": report.get("mesh_recording"),
                  "benchmark_native_blob": report.get("benchmark_native_blob")}))
for case, result in report.get("gpu_record_tests", {}).items():
    print(json.dumps({"phase": "gpu_record_tests", "case": case, **result}))
for phase in ("shader_check", "shader_layout_test", "mesh_scope_test", "gpu_check"):
    result = report.get(phase)
    if result is not None:
        print(json.dumps({"phase": phase, "exit_code": result["cargo_exit_code"],
                          "error_counts": result["error_counts"], "tests_passed": result["tests_passed"],
                          "public_module_errors": result["public_module_errors"],
                          "public_module_errors_total": result["public_module_errors_total"]}))
raise SystemExit(rc)
