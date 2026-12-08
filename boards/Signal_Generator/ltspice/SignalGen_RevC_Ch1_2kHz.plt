[Transient Analysis]
{
   Npanes: 2
   {
      traces: 1 {524290,0,"V(bipolar_out)"}
      X: ('m',1,0,0.0001,0.001)
      Y[0]: (' ',0,-4,1,4)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,0,-4,1,4)
      Log: 0 0 0
      GridStyle: 1
   },
   {
      traces: 1 {524291,0,"V(dac_out_unipolar)"}
      X: ('m',1,0,0.0001,0.001)
      Y[0]: (' ',0,-4,1,4)
      Y[1]: ('_',0,1e+308,0,-1e+308)
      Volts: (' ',0,0,0,-4,1,4)
      Log: 0 0 0
      GridStyle: 1
   }
}
