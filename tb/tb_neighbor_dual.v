`timescale 1ns/1ps
module tb_neighbor_dual;
    reg clk, rst_n;
    reg [7:0] a, b;
    wire [7:0] ao, bo;
    integer k;
    dual_lane dut (.clk(clk), .rst_n(rst_n), .a_in(a), .b_in(b), .a_out(ao), .b_out(bo));
    initial clk = 0;
    always #1 clk = ~clk;
    initial begin
        rst_n = 0; a = 8'h11; b = 8'h22;
        repeat (2) @(negedge clk); rst_n = 1;
        @(negedge clk);
        if (ao !== 8'h11 || bo !== 8'h22) begin $display("DUAL_FAIL"); $finish; end
        $display("DUAL_OK a=%h b=%h", ao, bo);

        // 双线锁甲/锁乙：两路各自翻转多拍，旁路必须私线私读，互不串改
        for (k = 0; k < 8; k = k + 1) begin
            @(negedge clk);
            a = a ^ 8'hFF;          // 甲路整字节翻转
            if (ao !== a) begin $display("DUAL_LOCK_A_FAIL k=%0d", k); $finish; end
            if (bo !== b) begin $display("DUAL_LOCK_B_FAIL k=%0d", k); $finish; end
            @(negedge clk);
            b = b ^ 8'h0F;          // 乙路翻转，甲路不动
            if (bo !== b) begin $display("DUAL_LOCK_B2_FAIL k=%0d", k); $finish; end
            if (ao !== a) begin $display("DUAL_LOCK_A2_FAIL k=%0d", k); $finish; end
        end
        if (ao === bo) begin $display("DUAL_FAIL leaked equal"); $finish; end
        $display("DUAL_LOCK_OK a=%h b=%h", ao, bo);
        $display("TB_PASS neighbor");
        $finish;
    end
endmodule
