const std = @import("std");

pub fn encode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {
    var out: std.ArrayList(u8) = .empty;
    errdefer out.deinit(allocator);
    var i: usize = 0;
    while (i < input.len) {
        const ch = input[i];
        var count: usize = 1;
        while (i + count < input.len and input[i + count] == ch) : (count += 1) {}
        if (count > 1) {
            var buf: [32]u8 = undefined;
            const digits = try std.fmt.bufPrint(&buf, "{d}", .{count});
            try out.appendSlice(allocator, digits);
        }
        try out.append(allocator, ch);
        i += count;
    }
    return out.toOwnedSlice(allocator);
}

pub fn decode(allocator: std.mem.Allocator, input: []const u8) ![]u8 {
    var out: std.ArrayList(u8) = .empty;
    errdefer out.deinit(allocator);
    var count: usize = 0;
    for (input) |ch| {
        if (std.ascii.isDigit(ch)) {
            count = count * 10 + (ch - '0');
        } else {
            const repeat = if (count == 0) 1 else count;
            try out.appendNTimes(allocator, ch, repeat);
            count = 0;
        }
    }
    return out.toOwnedSlice(allocator);
}
