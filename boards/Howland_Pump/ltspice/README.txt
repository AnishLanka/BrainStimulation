HOWLAND PUMP - LTSPICE

HowlandPump_BoardNames.asc   The one to open. Same circuit as below, renamed and
                             redrawn so the parts and nets match the Rev B board.
HowlandPump.asc              The team's original, dated 2026-10-20, untouched.
OPA462.LIB                   TI's OPA462 SPICE model (released 02SEP2022). Both
                             schematics .include it, so keep it in this folder.

Open either .asc in LTspice and run it. Nothing else is needed.
A picture of the renamed schematic is in ../slide_images/HowlandPump_BoardNames.png.


WHAT IT SIMULATES

Input   Vcmd = SINE(0 2.5V 30k), a 2.5 V amplitude sine at 30 kHz, the top of the
        stimulation band. 2.5 V across the 500 ohm sense resistance is 5 mA.
Rails   +40 V and -40 V, ideal sources, so the Boost and Rail Splitter are not part
        of this simulation.
Load    Rload = 5 k, the worst case of the 2-5 k electrode range.
Parts   R1 = R5 = R6 = 100 k, Rchain = 99.5 k, Rsense = 0.5 k.

The .meas directives print the command, amplifier output and electrode voltages and
the load current. Results appear in the SPICE error log after a run (Ctrl-L, or
View > SPICE Error Log).


WHAT CHANGED IN THE RENAMED VERSION

Nothing electrical. Values, sources, the load, the node order of every part and the
simulation directives are the original file's. Only names and layout changed, and
the .meas lines were updated to the new net names so they still resolve.

  original          renamed      what it is on the board
  V1 SINE(...)      Vcmd         the command input at J2
  V2 40V            Vp40         the +40 V rail at J1
  V3 -40V           Vn40         the -40 V rail at J1
  R1 100k           R1           R1
  R2 99.5k          Rchain       R2, R7-R11, RV1 and R12 in series
  R4 100k           R6           R6
  R5 100k           R5           R5
  R6 0.5k           Rsense       R13 + R4 in series
  Rload 5k          Rload        the electrode load (the board's Rload1 is DNP)
  U1 OPA462         U1           U1
  net Vin           CMD          CMD
  net N001          VP           VP, the op amp's + input
  net N002          VN           VN, the op amp's - input
  net Vout          AMP_OUT      AMP_OUT
  net Vload         OUT          OUT, the electrode output at J3
  net V+ / V-       P40 / N40    +40 / -40 (a SPICE name cannot start with + or -)
  net 0             0            MID, this channel's 0 V reference

Careful: the original file's R4 is the renamed R6, and its R6 is the renamed Rsense.
Those two designators swap meaning between the original sim and the board, which is
why this was worth renaming.


NOTE ON Rchain - WHY THE SIMULATION PASSES AND REV A DID NOT

For constant current the feedback chain must equal R1 minus the sense resistance.
Here that is 100 k - 0.5 k = 99.5 k, and Rchain is set to exactly 99.5 k, so this
simulation is balanced and behaves as a current source.

The Rev A board's chain is 95.5 k, about 4 k short. See HowlandPump_RevB_README.md
for what that does. The simulation and the board were therefore not built to the
same value, which is why one works and the other does not. This has not yet been
confirmed on the bench.


OTHER SIMULATION IN THIS REPO

simulations/LTspice/BrainStim_OneChannel.asc
  One complete channel, battery through to the electrodes, with the Howland as one
  block among the Buck-Boost, isolated 12 V module, Boost, Rail Splitter and Signal
  Generator. Behavioural op-amp models rather than TI's, so it runs in seconds.
  Use that one to see the Howland working from the real rails; use these to look at
  the Howland by itself with the manufacturer's model.
