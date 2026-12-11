// 合装钩：多套成帧合跑时挂接
// policy_allred=1 连坐清空（policies/batch_allred：合装坏套连坐）
// policy_allred=0 只划非法（policies/batch_cutbad：合装坏套摘名）
// 单套自身的通过判定由 pack_bad 给出，与单份成帧作业的口径一致，本钩不改。
module batch_lane #(
    parameter POLICY_ALLRED = 1'b0
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] pack_id,
    input  wire       pack_bad,
    output reg  [3:0] accepted_id,
    output reg        reject
);
    // 连坐清空口径下，队列中出现过任一非法套即锁存，后续合法套也不得留名
    reg batch_poisoned;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            accepted_id    <= 4'd0;
            reject         <= 1'b0;
            batch_poisoned <= 1'b0;
        end else begin
            reject <= pack_bad;
            if (POLICY_ALLRED) begin
                // 连坐清空：见过非法套后整册作废；当前套非法同样不收
                batch_poisoned <= batch_poisoned | pack_bad;
                accepted_id    <= (pack_bad | batch_poisoned) ? 4'd0 : pack_id;
            end else begin
                // 只划非法：仅摘非法套的名，合法套照常留名，不受排位影响
                batch_poisoned <= 1'b0;
                accepted_id    <= pack_bad ? 4'd0 : pack_id;
            end
        end
    end
endmodule
