`timescale 1ns/1ps
// 合装钩对拍：连坐清空口径（policies/batch_allred：合装坏套连坐）
// 队列掺入任一非法套后，后续合法套一律不得留名，名册最终为空
module tb_batch_allred;
    reg clk, rst_n;
    reg [3:0] pack_id;
    reg       pack_bad;
    wire [3:0] accepted_id;
    wire       reject;

    reg [3:0] ids [0:2];
    reg       bad [0:2];
    reg [3:0] expect_accepted [0:2];
    integer   k;

    batch_lane #(.POLICY_ALLRED(1'b1)) u_allred (
        .clk(clk), .rst_n(rst_n), .pack_id(pack_id), .pack_bad(pack_bad),
        .accepted_id(accepted_id), .reject(reject)
    );

    initial clk = 0;
    always #1 clk = ~clk;

    task reset_dut;
        begin
            @(negedge clk); rst_n = 1'b0;
            pack_id = 4'd0; pack_bad = 1'b0;
            repeat (2) @(negedge clk); rst_n = 1'b1;
            @(negedge clk);
        end
    endtask

    task feed_and_check;
        begin
            for (k = 0; k < 3; k = k + 1) begin
                @(negedge clk);
                pack_id  = ids[k];
                pack_bad = bad[k];
                @(posedge clk); #1;
                if (accepted_id !== expect_accepted[k]) begin
                    $display("BATCH_FAIL allred k=%0d got=%h expect=%h",
                             k, accepted_id, expect_accepted[k]);
                    $finish;
                end
            end
        end
    endtask

    initial begin
        // 队列：头合法 / 中非法 / 尾合法
        ids[0] = 4'd1; bad[0] = 1'b0;
        ids[1] = 4'd2; bad[1] = 1'b1;
        ids[2] = 4'd3; bad[2] = 1'b0;
        // 连坐：首套合法先留名；中套非法触发毒锁并摘名；尾套被连坐不得留名
        expect_accepted[0] = 4'd1;
        expect_accepted[1] = 4'd0;
        expect_accepted[2] = 4'd0;

        reset_dut;
        feed_and_check;
        if (accepted_id !== 4'd0) begin
            $display("BATCH_FAIL allred final accepted=%h expect=0", accepted_id);
            $finish;
        end
        $display("BATCH_ALLRED_OK final_accepted=%h", accepted_id);

        // 冷启动（复位）后口径仍是连坐清空
        reset_dut;
        feed_and_check;
        if (accepted_id !== 4'd0) begin
            $display("BATCH_FAIL allred restart drift accepted=%h", accepted_id);
            $finish;
        end
        $display("TB_PASS batch_allred");
        $finish;
    end
endmodule
