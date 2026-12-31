import React from 'react';
import {Line} from 'react-chartjs-2';
import {Chart, LineElement, LinearScale, PointElement, TimeScale, Tooltip} from 'chart.js';
import 'chartjs-adapter-date-fns';
import {formatReading} from '../utils/format';

Chart.register(LineElement, LinearScale, PointElement, TimeScale, Tooltip);

// Every patient gets the same scale, so a small change looks small and a big one looks big.
// The scale grows when a reading doesn't fit
const PANES = [
    {type: 'BP', title: 'Blood pressure', color: '#FFD500', min: 50, max: 150, step: 50},
    {type: 'HR', title: 'Heart rate', color: '#ff0033', min: 50, max: 125, step: 25},
    {type: 'SpO2', title: 'SpO₂', color: '#00CFFF', min: 85, max: 100, step: 5},
];

const line = (readings, pick, color) => ({
    data: readings.map(r => ({x: new Date(r.timestamp).getTime(), y: pick(r)})),
    borderColor: color,
    backgroundColor: color,
    borderWidth: 2,
    pointRadius: 3,
    pointHitRadius: 12,
});

const optionsFor = (readings, {min, max, step}) => ({
    animation: false,
    maintainAspectRatio: false,
    layout: {padding: {top: 34, right: 8, left: 4}},
    scales: {
        x: {
            type: 'time',
            time: {displayFormats: {minute: 'HH:mm', hour: 'HH:mm', day: 'd MMM'}, tooltipFormat: 'd MMM, HH:mm'},
            grid: {color: 'rgba(0,0,0,0.05)'},
            ticks: {maxTicksLimit: 4, maxRotation: 0},
        },
        y: {
            suggestedMin: min,
            suggestedMax: max,
            grid: {color: 'rgba(0,0,0,0.05)'},
            ticks: {stepSize: step},
        },
    },
    plugins: {
        tooltip: {
            mode: 'index',
            displayColors: false,
            filter: item => item.datasetIndex === 0,
            callbacks: {label: item => formatReading(readings[item.dataIndex])},
        },
    },
});

/** One chart for each vital sign, drawn from the readings in the patient's record. */
export default function VitalsCharts({vitals, abnormal, worsening}) {
    return PANES.map(({type, title, color, ...scale}) => {
        const readings = vitals
            .filter(v => v.name === type)
            .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
        const latest = readings.at(-1);
        const notes = [
            abnormal.includes(type) && 'Outside the normal range',
            worsening.includes(type) && 'getting worse',
        ].filter(Boolean).join(', ');
        const datasets = [line(readings, r => r.value, color)];
        if (type === 'BP') datasets.push(line(readings, r => r.diastolic, color));

        return (
            <div key={type} className="vitals-pane">
                <div className="vitals-pane-chart">
                    <span className="vitals-pane-title">{title}</span>
                    <span className="vitals-pane-value">
                        {latest ? formatReading(latest) : 'No readings'}
                    </span>
                    <Line data={{datasets}} options={optionsFor(readings, scale)} aria-label={`${title} over time`}/>
                </div>
                <p className="vitals-pane-note">{notes}</p>
            </div>
        );
    });
}
