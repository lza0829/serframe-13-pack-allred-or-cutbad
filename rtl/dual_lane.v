// 双线旁路钩：邻线禁串用；两路独立直通，互不锁线、互不串改
// 对应 policies/dual_lock_a（双线锁甲）、dual_lock_b（双线锁乙）：
// 甲槽恒随甲路输入，乙槽恒随乙路输入，任一路输入翻转不得改写另一路读数。
module dual_lane (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a_in,
    input  wire [7:0] b_in,
    output wire [7:0] a_out,
    output wire [7:0] b_out
);
    assign a_out = a_in;
    assign b_out = b_in;
endmodule
