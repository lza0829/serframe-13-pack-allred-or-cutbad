`timescale 1ns/1ps
// 合装钩对拍：只划非法口径（policies/batch_cutbad：合装坏套摘名）
// 非法套摘名，其余合法套不论排位（头/中/尾）一律照常留名
module tb_batch_cutbad;
    reg clk, rst_n;
    reg [3:0] pack_id;
    reg       pack_bad;
    wire [3:0] accepted_id;
    wire       reject;

    reg [3:0] ids [0:2];
    reg       bad [0:2];
    reg [3:0] expect_accepted [0:2];
    integer   k;

    batch_lane #(.POLICY_ALLRED(1'b0)) u_cutbad (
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
                    $display("BATCH_FAIL cutbad k=%0d got=%h expect=%h",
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
        // 只划非法：头尾合法照常留名，中间非法摘名，不连坐、不挤排位
        expect_accepted[0] = 4'd1;
        expect_accepted[1] = 4'd0;
        expect_accepted[2] = 4'd3;

        reset_dut;
        feed_and_check;
        if (accepted_id !== 4'd3) begin
            $display("BATCH_FAIL cutbad tail accepted=%h expect=3", accepted_id);
            $finish;
        end
        $display("BATCH_CUTBAD_OK final_accepted=%h", accepted_id);

        // 冷启动（复位）后口径仍为只划非法
        reset_dut;
        feed_and_check;
        if (accepted_id !== 4'd3) begin
            $display("BATCH_FAIL cutbad restart drift accepted=%h", accepted_id);
            $finish;
        end
        $display("TB_PASS batch_cutbad");
        $finish;
    end
endmodule
