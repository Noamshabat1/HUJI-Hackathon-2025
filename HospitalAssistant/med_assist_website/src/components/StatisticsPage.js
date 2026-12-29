import React from 'react';
import useHospital from '../hooks/useHospital';
import {formatDays, formatPercent} from '../utils/format';
import ServicePage from './ServicePage';

const count = (patients, status) => patients.filter(p => p.status === status).length;

function StatisticsPage() {
    const {hospital, patients, error} = useHospital();
    const numbers = hospital ? [
        ['Beds in use', `${hospital.total_occupied} of ${hospital.total_capacity}`],
        ['Free beds', hospital.total_free_beds],
        ['Urgent patients', count(patients, 'urgent')],
        ['Ready to go home', count(patients, 'ready_for_discharge')],
        ['Average stay so far', formatDays(hospital.average_days_in_hospital)],
        ['Average risk score', hospital.average_patient_risk.toFixed(2)],
    ] : [];

    return (
        <ServicePage title="Hospital Stats" hospital={hospital} error={error}>
            <dl className="stat-grid">
                {numbers.map(([label, value]) => (
                    <div key={label}>
                        <dt>{label}</dt>
                        <dd>{value}</dd>
                    </div>
                ))}
            </dl>
            <div className="service-table">
                <table>
                    <thead>
                    <tr>
                        <th>Ward</th>
                        <th>Beds in use</th>
                        <th>Occupancy</th>
                        <th>Urgent</th>
                        <th>Ready to go home</th>
                        <th>Average risk</th>
                    </tr>
                    </thead>
                    <tbody>
                    {hospital?.wards.map(ward => (
                        <tr key={ward.ward_id}>
                            <td>{ward.name}</td>
                            <td>{ward.occupancy} of {ward.capacity}</td>
                            <td>
                                <div className="occupancy">
                                    <span className="occupancy-bar">
                                        <span style={{width: formatPercent(ward.load_factor)}}/>
                                    </span>
                                    {formatPercent(ward.load_factor)}
                                </div>
                            </td>
                            <td>{count(ward.patients, 'urgent')}</td>
                            <td>{count(ward.patients, 'ready_for_discharge')}</td>
                            <td>{ward.average_risk.toFixed(2)}</td>
                        </tr>
                    ))}
                    </tbody>
                </table>
            </div>
            {hospital?.bottlenecks.length > 0 && (
                <p>Nearly full: {hospital.bottlenecks.map(ward => ward.name).join(', ')}.</p>
            )}
        </ServicePage>
    );
}

export default StatisticsPage;
