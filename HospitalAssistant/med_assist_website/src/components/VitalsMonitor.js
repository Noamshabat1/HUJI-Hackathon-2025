import React, {useState} from 'react';
import useMonitorRecording from '../hooks/useMonitorRecording';
import {formatTime} from '../utils/format';
import {alertText, hourMarks, latestOf, MINUTE, rangeText, scaleOf, seriesOf, WINDOW} from '../utils/trend';
import './VitalsMonitor.css';

const CHANNELS = [
    {type: 'HR', title: 'Heart rate', unit: 'bpm', color: '#27e05b', min: 40, max: 140, step: 20},
    {type: 'SpO2', title: 'Oxygen (SpO₂)', unit: '%', color: '#22d3ee', min: 85, max: 100, step: 5},
    {type: 'BP', title: 'Blood pressure', unit: 'mmHg', color: '#ff7d8c', min: 40, max: 180, step: 40},
    {type: 'RR', title: 'Breathing rate', unit: '/min', color: '#f5e050', min: 5, max: 35, step: 10},
];

// The drawing area, in the units of the SVG
const WIDTH = 250;
const HEIGHT = 100;
const LEFT = 30;
const RIGHT = WIDTH - 4;
const TOP = 8;
const BOTTOM = HEIGHT - 8;

const xOf = minute => LEFT + (RIGHT - LEFT) * minute / WINDOW;
const numberOf = ({value, diastolic}) => diastolic == null ? `${value}` : `${value}/${diastolic}`;

/** The line lifts wherever the sensor gave nothing. */
const linePath = (line, yOf) => {
    let isDown = false;
    return line.map(({minute, value}) => {
        const step = value == null ? '' : `${isDown ? 'L' : 'M'}${xOf(minute).toFixed(1)} ${yOf(value).toFixed(1)}`;
        isDown = value != null;
        return step;
    }).join('');
};

/** Blood pressure is a bar from the lower number to the upper one. */
const barPath = ({minute, value, diastolic}, yOf) => {
    const x = xOf(minute).toFixed(1);
    return `M${x} ${yOf(value).toFixed(1)}V${yOf(diastolic).toFixed(1)}m-2 0h4M${x} ${yOf(value).toFixed(1)}m-2 0h4`;
};

function Channel({channel, vitals, recording, range, isWorse, end, cursor, onCursor}) {
    const {type, title, unit, color} = channel;
    const {line, dots} = seriesOf(type, vitals, recording, end);
    const latest = latestOf(vitals, type);
    const {low, high, ticks} = scaleOf(channel, [...line, ...dots]);
    const yOf = value => BOTTOM - (BOTTOM - TOP) * (value - low) / (high - low);
    const limits = [range?.lower_low ?? range?.low, type === 'SpO2' ? null : range?.high].filter(limit => limit != null);
    const alert = alertText(latest, range, isWorse);

    const near = cursor == null ? null : [...line, ...dots]
        .filter(p => p.value != null && Math.abs(p.minute - cursor) <= (type === 'BP' || !line.length ? 45 : 5))
        .sort((a, b) => Math.abs(a.minute - cursor) - Math.abs(b.minute - cursor))[0];

    const follow = (event) => {
        const box = event.currentTarget.getBoundingClientRect();
        const x = (event.clientX - box.left) / box.width * WIDTH;
        const minute = (x - LEFT) / (RIGHT - LEFT) * WINDOW;
        onCursor(minute >= 0 && minute <= WINDOW ? minute : null);
    };

    return (
        <div className="monitor-channel" style={{color}}>
            <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${title}, 24 hours`}
                 onPointerMove={follow} onPointerDown={follow} onPointerLeave={() => onCursor(null)}>
                {hourMarks(end, 3).map(({minute}) => (
                    <line key={minute} className="monitor-grid" x1={xOf(minute)} x2={xOf(minute)} y1={TOP} y2={BOTTOM}/>
                ))}
                {ticks.map(tick => (
                    <g key={tick}>
                        <line className="monitor-grid" x1={LEFT} x2={RIGHT} y1={yOf(tick)} y2={yOf(tick)}/>
                        <text x={LEFT - 5} y={yOf(tick) + 3.5} textAnchor="end">{tick}</text>
                    </g>
                ))}
                {limits.map(limit => (
                    <line key={limit} className="monitor-limit" x1={LEFT} x2={RIGHT} y1={yOf(limit)} y2={yOf(limit)}/>
                ))}
                {type === 'BP'
                    ? <path className="monitor-line" d={[...line, ...dots].map(bar => barPath(bar, yOf)).join('')}/>
                    : <path className="monitor-line" d={linePath(line, yOf)}/>}
                {type !== 'BP' && dots.map(({minute, value}) => (
                    <circle key={minute} cx={xOf(minute)} cy={yOf(value)} r="2.4"/>
                ))}
                {cursor != null && <line className="monitor-cursor" x1={xOf(cursor)} x2={xOf(cursor)} y1="0" y2={HEIGHT}/>}
                {near && (
                    <text className="monitor-cursor-value" y={TOP + 8} x={xOf(cursor) + (cursor > WINDOW / 2 ? -5 : 5)}
                          textAnchor={cursor > WINDOW / 2 ? 'end' : 'start'}>
                        {numberOf(near)}
                    </text>
                )}
            </svg>
            <div className="monitor-now">
                <span className="monitor-title">{title}</span>
                {latest
                    ? <span className={`monitor-number ${type === 'BP' ? 'is-pair' : ''}`}>{numberOf(latest)}</span>
                    : <span className="monitor-none">No reading</span>}
                {alert && <strong className="monitor-alert">{alert}</strong>}
                {range && <span className="monitor-range">{rangeText(range, unit)}</span>}
            </div>
        </div>
    );
}

/**
 * The last 24 hours the way a bedside monitor shows them. The big numbers are always the latest
 * readings in the record. Pointing at a chart shows the values at that time.
 */
export default function VitalsMonitor({patient, ranges}) {
    const recording = useMonitorRecording(patient.patient_id);
    const [cursor, setCursor] = useState(null); // minutes since the start of the window
    const times = patient.vitals.map(v => new Date(v.timestamp).getTime());
    const end = times.length ? Math.max(...times) : Date.now();

    return (
        <div className="monitor">
            <div className="monitor-header">
                <span>Trends, 24 hours</span>
                <span>
                    {cursor != null
                        ? formatTime(end - (WINDOW - cursor) * MINUTE)
                        : times.length > 0 && `Last reading ${formatTime(end)}`}
                </span>
            </div>
            {CHANNELS.map(channel => (
                <Channel key={channel.type} channel={channel} vitals={patient.vitals} recording={recording}
                         range={ranges?.[channel.type]} isWorse={patient.worsening_vitals.includes(channel.type)}
                         end={end} cursor={cursor} onCursor={setCursor}/>
            ))}
            <div className="monitor-times" aria-hidden="true">
                <svg viewBox={`0 0 ${WIDTH} 18`}>
                    {hourMarks(end, 6).map(({minute, label}) => (
                        <text key={minute} x={xOf(minute)} y="12" textAnchor="middle">{label}</text>
                    ))}
                </svg>
            </div>
        </div>
    );
}
