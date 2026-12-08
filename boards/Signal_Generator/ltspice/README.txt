SIGNAL GENERATOR - LTSPICE

SignalGen_RevC_Ch1.asc            Channel 1 laid out like the board schematic, with
                                  every channel-1 part under its board designator.
                                  Open in LTspice, press Run.
SignalGen_RevC_Ch1_2kHz.cir/.plt  The same circuit as a netlist at 2 kHz, and the
                                  plot layout.
SignalGen_RevC_Ch1_30kHz.cir/.plt The same at 30 kHz.

Pictures of the schematic and the plots are in ../slide_images/
(SignalGen_RevC_Ch1.png, ..._2kHz_waveform.png, ..._30kHz_waveform.png, and
SignalGen_RevC_Ch1_all.png with all three in one picture).

To reproduce a waveform screenshot: open the .cir in LTspice and run it. The .plt
beside it sets both panes to the same -4 V to +4 V scale.

U1 (ISOW7741), U3 (DAC8830) and PS1 (IA0305S) have no SPICE models, so each is a
drawn box with stand-in sources inside: Viso, Bdac + Rdac, and Vp5 / Vn5. Rdac is
the DAC's 6.25 kohm output resistance. The SPI lines are drawn but carry no signal.
The OPA2192 is a behavioural model, not TI's.

Differences from the board: R15 is 1 mohm because LTspice rejects 0 ohm; Vsys
stands for the Pico's 3.3 V; Riso (1 Meg) gives the primary side a reference for
the simulator; Rhowland is the Howland board's 100 k input. Test points and
channel 2 are left out. LTspice warns that FAULT_TO_PICO has one connection, which
is expected: the fault output of U1 is not modelled.

In the netlists DAC_OUT_UNIPOLAR and BIPOLAR_OUT are called DAC and CMD so the
traces read V(dac) and V(cmd).


older_versions/

The first, smaller drawing of the same channel (SignalGen_Channel.asc: just the
DAC stand-in and the two OPA2192 stages), with its netlists and screenshots. Same
results. Kept for reference; use the Rev C sheet above.
