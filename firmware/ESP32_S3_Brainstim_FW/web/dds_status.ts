export interface DdsStatus {
  ch: string; freq: number; amp: number; wave: string;
  state: string; current: number; out: boolean; fault: boolean;
  /** Electrode peak voltage in volts; null when the sense circuit reports no signal. */
  vpk: number | null;
  /** Impedance magnitude in ohms; null when unknown (no current, or older firmware). */
  z: number | null;
  /** The card tripped on an open electrode. */
  electrode: boolean;
}

const STATUS_RE =
  /^DDS S([0-3]) FREQ=([\d.]+) WAVE=(\w+) AMP=([\d.]+) STATE=(\w+) CURRENT=([\d.]+) OUT=([01]) DUMMY=([01])(?: VPK=(-?[\d.]+) Z=(\d+))?( FAULT)?( ELECTRODE)?$/;

export function parseStatusLine(line: string): DdsStatus | null {
  const miss = line.match(/^DDS S([0-3]) (NOT_PRESENT|ERR.*)$/);
  if (miss) {
    const absent = miss[2] === 'NOT_PRESENT';
    return { ch: miss[1], freq: 0, amp: 0, wave: 'SINE', state: absent ? 'N/A' : 'ERR',
             current: 0, out: false, fault: !absent, vpk: null, z: null, electrode: false };
  }
  const m = line.match(STATUS_RE);
  if (!m) return null;
  return { ch: m[1], freq: Number(m[2]), wave: m[3], amp: Number(m[4]), state: m[5],
           current: Number(m[6]), out: m[7] === '1', fault: Boolean(m[11]),
           vpk: m[9] !== undefined && Number(m[9]) >= 0 ? Number(m[9]) : null,
           z: m[10] !== undefined && Number(m[10]) > 0 ? Number(m[10]) : null,
           electrode: Boolean(m[12]) };
}

const TRANSITION_STATES = ['PRECHARGE', 'CONNECT', 'RAMP_UP', 'RAMP_DOWN', 'DISCONNECT'];

/** 3 = delivering set current, 2 = switching or ramping, 0 = no output / unknown. */
export function stateRank(state: string): number {
  if (state === 'ACTIVE') return 3;
  return TRANSITION_STATES.includes(state) ? 2 : 0;
}

/** Text for an unsolicited "ALERT S<n> <reason> ..." line, or null if the line is not an alert. */
export function alertText(line: string): string | null {
  const m = line.match(/^ALERT S([0-3]) (\w+)/);
  if (!m) return null;
  const ch = `Channel ${m[1]}`;
  if (m[2] === 'ELECTRODE') return `${ch}: electrode disconnected. Stimulation is ramping down. Check the electrodes, then reset.`;
  if (m[2] === 'SENSE') return `${ch}: electrode voltage sensing has no signal. Stimulation is ramping down.`;
  return `${ch}: the channel reported a fault. Stimulation is ramping down.`;
}

/** "2.47 kΩ", "850 Ω" or "" when the impedance is unknown. */
export function impedanceText(d: DdsStatus | undefined): string {
  if (!d || d.z === null) return '';
  return d.z >= 1000 ? `${(d.z / 1000).toFixed(2)} kΩ` : `${d.z} Ω`;
}

export function channelLabel(d: DdsStatus | undefined): string {
  if (!d) return '—';
  if (d.electrode) return 'NO ELECTRODE';
  if (d.fault) return 'FAULT';
  if (d.state === 'N/A') return 'N/A';
  const rank = stateRank(d.state);
  return rank === 3 ? 'ON' : rank === 2 ? 'RAMP' : 'OFF';
}
