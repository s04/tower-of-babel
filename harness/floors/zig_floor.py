"""Floor 01 (Zig): Hard systems coding challenges verified by `zig test` (Zig 0.16)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from harness.llm import ModelCandidate, call_free_pool
from harness.utils import FloorOutcome, REPO_ROOT, extract_fenced_block, utc_now_iso, write_json

FLOOR_ID = "01-zig"
FLOOR_DIR = REPO_ROOT / "floors" / FLOOR_ID


@dataclass(frozen=True)
class ZigChallenge:
    slug: str
    title: str
    difficulty: int
    instructions: str
    starter: str
    tests: str
    seed_solution: str


CHALLENGES: list[ZigChallenge] = [
    ZigChallenge(
        slug="rle",
        title="Run-Length Encoding",
        difficulty=2,
        instructions=(
            "Implement ASCII run-length encoding and decoding.\n"
            "`encode(allocator, input)` collapses consecutive identical bytes into `<count><char>` when count > 1, "
            "or just `<char>` when count == 1. Empty input returns an empty slice.\n"
            "`decode(allocator, input)` reverses the encoding (multi-digit counts supported)."
        ),
        starter=(
            'const std = @import("std");\n\n'
            "pub fn encode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {\n"
            "    _ = allocator;\n"
            "    _ = input;\n"
            "    @compileError(\"implement encode\");\n"
            "}\n\n"
            "pub fn decode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {\n"
            "    _ = allocator;\n"
            "    _ = input;\n"
            "    @compileError(\"implement decode\");\n"
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            'test "encode empty" {\n'
            "    const out = try sol.encode(std.testing.allocator, \"\");\n"
            "    defer std.testing.allocator.free(out);\n"
            '    try std.testing.expectEqualStrings("", out);\n'
            "}\n\n"
            'test "encode runs" {\n'
            '    const out = try sol.encode(std.testing.allocator, "WWWWWWWWWWWWBWWWWWWWWWWWWBBBWWWWWWWWWWWWWWWWWWWWWWWWB");\n'
            "    defer std.testing.allocator.free(out);\n"
            '    try std.testing.expectEqualStrings("12WB12W3B24WB", out);\n'
            "}\n\n"
            'test "decode runs" {\n'
            '    const out = try sol.decode(std.testing.allocator, "12WB12W3B24WB");\n'
            "    defer std.testing.allocator.free(out);\n"
            '    try std.testing.expectEqualStrings("WWWWWWWWWWWWBWWWWWWWWWWWWBBBWWWWWWWWWWWWWWWWWWWWWWWWB", out);\n'
            "}\n\n"
            'test "roundtrip spaces" {\n'
            '    const orig = "  hsqq qww  ";\n'
            "    const enc = try sol.encode(std.testing.allocator, orig);\n"
            "    defer std.testing.allocator.free(enc);\n"
            "    const dec = try sol.decode(std.testing.allocator, enc);\n"
            "    defer std.testing.allocator.free(dec);\n"
            "    try std.testing.expectEqualStrings(orig, dec);\n"
            "}\n"
        ),
        seed_solution=(
            'const std = @import("std");\n\n'
            "pub fn encode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {\n"
            "    var out: std.ArrayList(u8) = .empty;\n"
            "    errdefer out.deinit(allocator);\n"
            "    var i: usize = 0;\n"
            "    while (i < input.len) {\n"
            "        const ch = input[i];\n"
            "        var count: usize = 1;\n"
            "        while (i + count < input.len and input[i + count] == ch) : (count += 1) {}\n"
            "        if (count > 1) {\n"
            "            var buf: [32]u8 = undefined;\n"
            '            const digits = try std.fmt.bufPrint(&buf, "{d}", .{count});\n'
            "            try out.appendSlice(allocator, digits);\n"
            "        }\n"
            "        try out.append(allocator, ch);\n"
            "        i += count;\n"
            "    }\n"
            "    return out.toOwnedSlice(allocator);\n"
            "}\n\n"
            "pub fn decode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {\n"
            "    var out: std.ArrayList(u8) = .empty;\n"
            "    errdefer out.deinit(allocator);\n"
            "    var count: usize = 0;\n"
            "    for (input) |ch| {\n"
            "        if (std.ascii.isDigit(ch)) {\n"
            "            count = count * 10 + (ch - '0');\n"
            "        } else {\n"
            "            const repeat = if (count == 0) 1 else count;\n"
            "            try out.appendNTimes(allocator, ch, repeat);\n"
            "            count = 0;\n"
            "        }\n"
            "    }\n"
            "    return out.toOwnedSlice(allocator);\n"
            "}\n"
        ),
    ),
    ZigChallenge(
        slug="roman-numerals",
        title="Roman Numerals",
        difficulty=2,
        instructions="Convert positive integers 1..3999 to uppercase Roman numerals in `toRoman(allocator, value)`.",
        starter=(
            'const std = @import("std");\n\n'
            "pub fn toRoman(allocator: std.mem.Allocator, value: u16) ![]u8 {\n"
            "    _ = allocator;\n"
            "    _ = value;\n"
            "    @compileError(\"implement toRoman\");\n"
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            "fn expectRoman(n: u16, expected: []const u8) !void {\n"
            "    const got = try sol.toRoman(std.testing.allocator, n);\n"
            "    defer std.testing.allocator.free(got);\n"
            "    try std.testing.expectEqualStrings(expected, got);\n"
            "}\n\n"
            'test "basic numerals" {\n'
            '    try expectRoman(1, "I");\n'
            '    try expectRoman(4, "IV");\n'
            '    try expectRoman(9, "IX");\n'
            '    try expectRoman(42, "XLII");\n'
            '    try expectRoman(99, "XCIX");\n'
            '    try expectRoman(1999, "MCMXCIX");\n'
            '    try expectRoman(3999, "MMMCMXCIX");\n'
            "}\n"
        ),
        seed_solution=(
            'const std = @import("std");\n\n'
            "const Entry = struct { value: u16, symbol: []const u8 };\n"
            "const table = [_]Entry{\n"
            '    .{ .value = 1000, .symbol = "M" }, .{ .value = 900, .symbol = "CM" },\n'
            '    .{ .value = 500, .symbol = "D" },  .{ .value = 400, .symbol = "CD" },\n'
            '    .{ .value = 100, .symbol = "C" },  .{ .value = 90, .symbol = "XC" },\n'
            '    .{ .value = 50, .symbol = "L" },   .{ .value = 40, .symbol = "XL" },\n'
            '    .{ .value = 10, .symbol = "X" },   .{ .value = 9, .symbol = "IX" },\n'
            '    .{ .value = 5, .symbol = "V" },    .{ .value = 4, .symbol = "IV" },\n'
            '    .{ .value = 1, .symbol = "I" },\n'
            "};\n\n"
            "pub fn toRoman(allocator: std.mem.Allocator, value: u16) ![]u8 {\n"
            "    var out: std.ArrayList(u8) = .empty;\n"
            "    errdefer out.deinit(allocator);\n"
            "    var rem = value;\n"
            "    for (table) |entry| {\n"
            "        while (rem >= entry.value) {\n"
            "            try out.appendSlice(allocator, entry.symbol);\n"
            "            rem -= entry.value;\n"
            "        }\n"
            "    }\n"
            "    return out.toOwnedSlice(allocator);\n"
            "}\n"
        ),
    ),
    ZigChallenge(
        slug="luhn",
        title="Luhn Checksum",
        difficulty=2,
        instructions=(
            "Implement `isValid(input: []const u8) bool` for the Luhn algorithm.\n"
            "Ignore ASCII spaces. Reject any non-digit non-space character or strings with fewer than 2 digits.\n"
            "Double every second digit from the right (subtract 9 if > 9); valid iff total % 10 == 0."
        ),
        starter=(
            "pub fn isValid(input: []const u8) bool {\n"
            "    _ = input;\n"
            "    return false;\n"
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            'test "valid and invalid luhn" {\n'
            '    try std.testing.expect(!sol.isValid("1"));\n'
            '    try std.testing.expect(!sol.isValid(" 0"));\n'
            '    try std.testing.expect(sol.isValid("055 444 285"));\n'
            '    try std.testing.expect(!sol.isValid("055 444 286"));\n'
            '    try std.testing.expect(!sol.isValid("059a"));\n'
            '    try std.testing.expect(sol.isValid("0000 0"));\n'
            "}\n"
        ),
        seed_solution=(
            "pub fn isValid(input: []const u8) bool {\n"
            "    var sum: u32 = 0;\n"
            "    var digits: usize = 0;\n"
            "    var i: usize = input.len;\n"
            "    while (i > 0) {\n"
            "        i -= 1;\n"
            "        const ch = input[i];\n"
            "        if (ch == ' ') continue;\n"
            "        if (ch < '0' or ch > '9') return false;\n"
            "        var d: u32 = ch - '0';\n"
            "        if (digits % 2 == 1) {\n"
            "            d *= 2;\n"
            "            if (d > 9) d -= 9;\n"
            "        }\n"
            "        sum += d;\n"
            "        digits += 1;\n"
            "    }\n"
            "    return digits > 1 and sum % 10 == 0;\n"
            "}\n"
        ),
    ),
    ZigChallenge(
        slug="matching-brackets",
        title="Matching Brackets",
        difficulty=3,
        instructions="Return true iff all (), [], {} brackets in `input` are properly balanced and nested.",
        starter=(
            'const std = @import("std");\n\n'
            "pub fn isBalanced(allocator: std.mem.Allocator, input: []const u8) !bool {\n"
            "    _ = allocator;\n"
            "    _ = input;\n"
            "    return false;\n"
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            'test "brackets" {\n'
            '    try std.testing.expect(try sol.isBalanced(std.testing.allocator, ""));\n'
            '    try std.testing.expect(try sol.isBalanced(std.testing.allocator, "([{}({}[])])"));\n'
            '    try std.testing.expect(!try sol.isBalanced(std.testing.allocator, "{[)][]}"));\n'
            '    try std.testing.expect(!try sol.isBalanced(std.testing.allocator, "((("));\n'
            '    try std.testing.expect(try sol.isBalanced(std.testing.allocator, "\\\\left(\\\\begin{array}{cc} \\\\frac{1}{3} \\\\end{array}\\\\right)"));\n'
            "}\n"
        ),
        seed_solution=(
            'const std = @import("std");\n\n'
            "pub fn isBalanced(allocator: std.mem.Allocator, input: []const u8) !bool {\n"
            "    var stack: std.ArrayList(u8) = .empty;\n"
            "    defer stack.deinit(allocator);\n"
            "    for (input) |ch| {\n"
            "        switch (ch) {\n"
            "            '(' => try stack.append(allocator, ')'),\n"
            "            '[' => try stack.append(allocator, ']'),\n"
            "            '{' => try stack.append(allocator, '}'),\n"
            "            ')', ']', '}' => {\n"
            "                if (stack.items.len == 0 or stack.pop().? != ch) return false;\n"
            "            },\n"
            "            else => {},\n"
            "        }\n"
            "    }\n"
            "    return stack.items.len == 0;\n"
            "}\n"
        ),
    ),
    ZigChallenge(
        slug="sieve",
        title="Sieve of Eratosthenes",
        difficulty=3,
        instructions=(
            "Implement `primes(buffer: []u32, limit: u32) []u32` returning a slice of `buffer` filled with all primes <= `limit` in ascending order."
        ),
        starter=(
            "pub fn primes(buffer: []u32, limit: u32) []u32 {\n"
            "    _ = buffer;\n"
            "    _ = limit;\n"
            "    return &.{};\n"
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            'test "sieve primes" {\n'
            "    var buf: [64]u32 = undefined;\n"
            "    try std.testing.expectEqualSlices(u32, &.{}, sol.primes(&buf, 1));\n"
            "    try std.testing.expectEqualSlices(u32, &.{ 2, 3, 5, 7 }, sol.primes(&buf, 10));\n"
            "    try std.testing.expectEqualSlices(u32, &.{ 2, 3, 5, 7, 11, 13, 17, 19, 23, 29 }, sol.primes(&buf, 30));\n"
            "}\n"
        ),
        seed_solution=(
            "pub fn primes(buffer: []u32, limit: u32) []u32 {\n"
            "    var count: usize = 0;\n"
            "    if (limit < 2) return buffer[0..0];\n"
            "    var n: u32 = 2;\n"
            "    while (n <= limit) : (n += 1) {\n"
            "        var is_prime = true;\n"
            "        for (buffer[0..count]) |p| {\n"
            "            if (p * p > n) break;\n"
            "            if (n % p == 0) {\n"
            "                is_prime = false;\n"
            "                break;\n"
            "            }\n"
            "        }\n"
            "        if (is_prime and count < buffer.len) {\n"
            "            buffer[count] = n;\n"
            "            count += 1;\n"
            "        }\n"
            "    }\n"
            "    return buffer[0..count];\n"
            "}\n"
        ),
    ),
    ZigChallenge(
        slug="rail-fence",
        title="Rail Fence Cipher",
        difficulty=4,
        instructions=(
            "Implement `encode(allocator, text, rails)` and `decode(allocator, text, rails)` for the Rail Fence cipher.\n"
            "When `rails <= 1` or `text.len <= 1`, return a copy of `text`."
        ),
        starter=(
            'const std = @import("std");\n\n'
            "pub fn encode(allocator: std.mem.Allocator, text: []const u8, rails: usize) ![]u8 {\n"
            "    _ = allocator;\n"
            "    _ = text;\n"
            "    _ = rails;\n"
            '    @compileError("implement encode");\n'
            "}\n\n"
            "pub fn decode(allocator: std.mem.Allocator, text: []const u8, rails: usize) ![]u8 {\n"
            "    _ = allocator;\n"
            "    _ = text;\n"
            "    _ = rails;\n"
            '    @compileError("implement decode");\n'
            "}\n"
        ),
        tests=(
            'const std = @import("std");\n'
            'const sol = @import("solution.zig");\n\n'
            'test "rail fence encode and decode" {\n'
            '    const enc = try sol.encode(std.testing.allocator, "WEAREDISCOVEREDFLEEATONCE", 3);\n'
            "    defer std.testing.allocator.free(enc);\n"
            '    try std.testing.expectEqualStrings("WECRLTEERDSOEEFEAOCAIVDEN", enc);\n'
            "    const dec = try sol.decode(std.testing.allocator, enc, 3);\n"
            "    defer std.testing.allocator.free(dec);\n"
            '    try std.testing.expectEqualStrings("WEAREDISCOVEREDFLEEATONCE", dec);\n'
            "}\n"
        ),
        seed_solution=(
            'const std = @import("std");\n\n'
            "fn railFor(idx: usize, rails: usize) usize {\n"
            "    const cycle = 2 * (rails - 1);\n"
            "    const pos = idx % cycle;\n"
            "    return if (pos < rails) pos else cycle - pos;\n"
            "}\n\n"
            "pub fn encode(allocator: std.mem.Allocator, text: []const u8, rails: usize) ![]u8 {\n"
            "    if (rails <= 1 or text.len <= 1) return allocator.dupe(u8, text);\n"
            "    var out = try allocator.alloc(u8, text.len);\n"
            "    var write_idx: usize = 0;\n"
            "    for (0..rails) |r| {\n"
            "        for (text, 0..) |ch, i| {\n"
            "            if (railFor(i, rails) == r) {\n"
            "                out[write_idx] = ch;\n"
            "                write_idx += 1;\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    return out;\n"
            "}\n\n"
            "pub fn decode(allocator: std.mem.Allocator, text: []const u8, rails: usize) ![]u8 {\n"
            "    if (rails <= 1 or text.len <= 1) return allocator.dupe(u8, text);\n"
            "    var out = try allocator.alloc(u8, text.len);\n"
            "    var read_idx: usize = 0;\n"
            "    for (0..rails) |r| {\n"
            "        for (0..text.len) |i| {\n"
            "            if (railFor(i, rails) == r) {\n"
            "                out[i] = text[read_idx];\n"
            "                read_idx += 1;\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    return out;\n"
            "}\n"
        ),
    ),
]

SYSTEM_PROMPT = """You are building Floor 01 (Zig 0.16) of the Tower of Babel.
Return exactly ONE fenced ```zig code block containing the complete `solution.zig` file. No prose.

Zig 0.16 rules:
- Use `std.ArrayList(T) = .empty;` and pass `allocator` to `.append(allocator, x)`, `.appendSlice(allocator, s)`, `.toOwnedSlice(allocator)`, and `.deinit(allocator)`.
- Logical operators are `and` / `or` (never `&&` / `||`).
- Copy slices with `@memcpy(dst, src)` (no `std.mem.copy`).
- `var` locals that are never mutated are a compile error; use `const`.
- `if`, `while`, `switch` conditions need parentheses.
- Match the exact public function names and signatures from the starter file."""


def find_zig_bin() -> str:
    env_bin = os.getenv("ZIG_BIN", "").strip()
    if env_bin:
        return env_bin
    for candidate in (
        REPO_ROOT / ".tools" / "zig-0.16.0" / "zig",
        REPO_ROOT.parent / "zigsyphus" / ".tools" / "zig-0.16.0" / "zig",
    ):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which("zig") or "zig"


def _solved_slugs() -> set[str]:
    solved: set[str] = set()
    if not FLOOR_DIR.exists():
        return solved
    for meta_path in FLOOR_DIR.glob("*/meta.json"):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("status") == "shipped" and meta.get("challengeSlug"):
                solved.add(str(meta["challengeSlug"]))
        except Exception:
            continue
    return solved


def pick_challenge(seed: int) -> ZigChallenge:
    solved = _solved_slugs()
    unsolved = [c for c in CHALLENGES if c.slug not in solved]
    pool = unsolved if unsolved else CHALLENGES
    return pool[seed % len(pool)]


def run_zig_test(solution_code: str, tests_code: str) -> tuple[bool, str, float]:
    zig = find_zig_bin()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="babel-zig-") as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "solution.zig").write_text(solution_code, encoding="utf-8")
        (tmp_path / "test_solution.zig").write_text(tests_code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [zig, "test", "test_solution.zig", "--cache-dir", ".zig-cache"],
                cwd=tmp_path,
                text=True,
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError:
            return False, f"zig binary not found ({zig})", round(time.monotonic() - started, 2)
        except subprocess.TimeoutExpired:
            return False, "zig test timed out after 30s", round(time.monotonic() - started, 2)
        elapsed = round(time.monotonic() - started, 2)
        output = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, output[:2500], elapsed


def run_floor(*, mode: str = "live", seed: int = 0, max_repairs: int = 2) -> FloorOutcome:
    run_at = utc_now_iso()
    date_prefix = run_at[:10]
    challenge = pick_challenge(seed)
    slug = f"{date_prefix}-{challenge.slug}"

    if mode == "fixture":
        challenge = CHALLENGES[0]
        ok, output, elapsed = run_zig_test(challenge.seed_solution, challenge.tests)
        if not ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="failed",
                title=challenge.title,
                slug=slug,
                artifact_path="",
                summary=f"Seed Zig solution failed: {challenge.title}",
                provider="seed",
                model="seed/zig-0.16",
                routed_model="seed/zig-0.16",
                repairs=0,
                latency_seconds=elapsed,
                mode=mode,
                run_at=run_at,
                detail=output,
            )
        dest_dir = FLOOR_DIR / f"seed-{challenge.slug}"
        dest_dir.mkdir(parents=True, exist_ok=True)
        (dest_dir / "solution.zig").write_text(challenge.seed_solution, encoding="utf-8")
        meta = {
            "floor": FLOOR_ID,
            "slug": f"seed-{challenge.slug}",
            "challengeSlug": challenge.slug,
            "title": challenge.title,
            "difficulty": challenge.difficulty,
            "status": "shipped",
            "mode": mode,
            "provider": "seed",
            "model": "seed/zig-0.16",
            "routedModel": "seed/zig-0.16",
            "repairs": 0,
            "testDurationSeconds": elapsed,
            "runAt": run_at,
            "summary": f"Foundation Zig 0.16 solution for {challenge.title} passing `zig test`.",
        }
        write_json(dest_dir / "meta.json", meta)
        return FloorOutcome(
            floor=FLOOR_ID,
            status="shipped",
            title=challenge.title,
            slug=f"seed-{challenge.slug}",
            artifact_path=f"floors/{FLOOR_ID}/seed-{challenge.slug}/solution.zig",
            summary=meta["summary"],
            provider="seed",
            model="seed/zig-0.16",
            routed_model="seed/zig-0.16",
            repairs=0,
            latency_seconds=elapsed,
            mode=mode,
            run_at=run_at,
        )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Challenge: {challenge.title} ({challenge.slug}, difficulty {challenge.difficulty}/5)\n\n"
                f"Instructions:\n{challenge.instructions}\n\n"
                f"Starter `solution.zig`:\n```zig\n{challenge.starter}```\n\n"
                f"Tests (`zig test test_solution.zig`):\n```zig\n{challenge.tests}```"
            ),
        },
    ]

    pinned: ModelCandidate | None = None
    total_latency = 0.0
    transcript: list[dict[str, object]] = []
    last_err = ""
    last_code = ""
    provider = "none"
    req_model = ""
    routed_model = ""

    for repair_idx in range(max_repairs + 1):
        reply, used = call_free_pool(
            messages,
            seed=seed,
            pinned=pinned,
            temperature=0.2,
            max_tokens=4096,
        )
        total_latency += reply.latency_seconds
        transcript.append({"round": repair_idx, "ok": reply.ok, "model": reply.routed_model, "error": reply.error})
        if not reply.ok:
            return FloorOutcome(
                floor=FLOOR_ID,
                status="skipped" if repair_idx == 0 else "failed",
                title=challenge.title,
                slug=slug,
                artifact_path="",
                summary=f"No free model responded for {challenge.title}",
                provider=reply.provider,
                model=reply.requested_model,
                routed_model=reply.routed_model,
                repairs=repair_idx,
                latency_seconds=total_latency,
                mode=mode,
                run_at=run_at,
                detail=reply.error,
                transcript=transcript,
            )
        if pinned is None and used is not None:
            pinned = used
        provider = reply.provider
        req_model = reply.requested_model
        routed_model = reply.routed_model
        last_code = extract_fenced_block(reply.content, ("zig",))
        ok, output, test_elapsed = run_zig_test(last_code, challenge.tests)
        transcript[-1]["zigOk"] = ok
        transcript[-1]["zigOutput"] = output[:800]
        if ok:
            dest_dir = FLOOR_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "solution.zig").write_text(last_code, encoding="utf-8")
            meta = {
                "floor": FLOOR_ID,
                "slug": slug,
                "challengeSlug": challenge.slug,
                "title": challenge.title,
                "difficulty": challenge.difficulty,
                "status": "shipped",
                "mode": mode,
                "provider": provider,
                "model": req_model,
                "routedModel": routed_model,
                "repairs": repair_idx,
                "testDurationSeconds": test_elapsed,
                "runAt": run_at,
                "summary": f"{routed_model} passed `{challenge.title}` in Zig 0.16 ({repair_idx} repairs).",
            }
            write_json(dest_dir / "meta.json", meta)
            return FloorOutcome(
                floor=FLOOR_ID,
                status="shipped",
                title=challenge.title,
                slug=slug,
                artifact_path=f"floors/{FLOOR_ID}/{slug}/solution.zig",
                summary=meta["summary"],
                provider=provider,
                model=req_model,
                routed_model=routed_model,
                repairs=repair_idx,
                latency_seconds=total_latency,
                mode=mode,
                run_at=run_at,
                transcript=transcript,
            )
        last_err = output
        if repair_idx < max_repairs:
            messages.append({"role": "assistant", "content": f"```zig\n{last_code}```"})
            messages.append(
                {
                    "role": "user",
                    "content": f"`zig test` failed. Fix `solution.zig` and return only one fenced ```zig block.\n\nCompiler/test output:\n{output[:2000]}",
                }
            )

    return FloorOutcome(
        floor=FLOOR_ID,
        status="failed",
        title=challenge.title,
        slug=slug,
        artifact_path="",
        summary=f"{routed_model} failed `{challenge.title}` after {max_repairs + 1} attempts.",
        provider=provider,
        model=req_model,
        routed_model=routed_model,
        repairs=max_repairs,
        latency_seconds=total_latency,
        mode=mode,
        run_at=run_at,
        detail=last_err,
        transcript=transcript,
    )
