// Single-clock FIFO with a registered read output. See ../spec.md.
// DATA_WIDTH >= 1, DEPTH >= 2. All DEPTH locations are usable.
module sync_fifo #(
    parameter int unsigned DATA_WIDTH = 8,
    parameter int unsigned DEPTH      = 16
) (
    input  logic                       clk,
    input  logic                       rst_n,  // Synchronous, active low
    input  logic                       wr_en,
    input  logic                       rd_en,
    input  logic [DATA_WIDTH-1:0]      wr_data,
    output logic [DATA_WIDTH-1:0]      rd_data,
    output logic [$clog2(DEPTH+1)-1:0] count,
    output logic                       empty,
    output logic                       full
);

    // Pointers address 0..DEPTH-1. Occupancy must also represent DEPTH.
    localparam int PTR_WIDTH   = $clog2(DEPTH);
    localparam int COUNT_WIDTH = $clog2(DEPTH + 1);
    localparam logic [PTR_WIDTH-1:0] LAST_ADDR = PTR_WIDTH'(DEPTH - 1);

    logic [DATA_WIDTH-1:0] fifo [0:DEPTH-1];
    logic [PTR_WIDTH-1:0] wptr, rptr;
    logic take_write, take_read;

    // Equal pointers can mean empty or full. Count distinguishes the two.
    assign empty = (count == '0);
    assign full  = (count == COUNT_WIDTH'(DEPTH));

    // Both decisions use pre-edge occupancy. With both requests asserted,
    // empty accepts only the write, full only the read, otherwise both.
    assign take_write = wr_en && !full;
    assign take_read  = rd_en && !empty;

    // Reset invalidates stored words through count, so memory needs no reset.
    // Explicit wrap keeps both pointers in range for non-power-of-two depths.
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            wptr <= '0;
        end else if (take_write) begin
            fifo[wptr] <= wr_data;
            wptr <= (wptr == LAST_ADDR) ? '0 : wptr + 1'b1;
        end
    end

    // Hold the last word until an accepted read. A write into an empty
    // FIFO cannot bypass storage and appear directly on rd_data.
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            rptr    <= '0;
            rd_data <= '0;
        end else if (take_read) begin
            rd_data <= fifo[rptr];
            rptr    <= (rptr == LAST_ADDR) ? '0 : rptr + 1'b1;
        end
    end

    // A simultaneous enqueue and dequeue replace one word, preserving count.
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            count <= '0;
        end else begin
            case ({take_write, take_read})
                2'b10: count <= count + 1'b1;
                2'b01: count <= count - 1'b1;
                default: count <= count;
            endcase
        end
    end
endmodule
