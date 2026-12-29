import React, {useState} from 'react';
import {dischargePatient, finishItem} from '../api/patientApi';
import useHospital from '../hooks/useHospital';
import {formatDays} from '../utils/format';
import ServicePage from './ServicePage';

function DischargePage() {
    const {hospital, patients, error, reload} = useHospital();
    const [confirming, setConfirming] = useState(null); // the patient about to go home
    const [isBusy, setIsBusy] = useState(false);
    const [problem, setProblem] = useState('');

    const change = async (action) => {
        setIsBusy(true);
        setProblem('');
        try {
            await action();
        } catch (failure) {
            setProblem(failure.message);
        } finally {
            setConfirming(null);
            await reload();
            setIsBusy(false);
        }
    };

    const ready = patients.filter(p => p.status === 'ready_for_discharge');
    // The closest to going home first
    const waiting = patients.filter(p => p.status !== 'ready_for_discharge')
        .sort((a, b) => a.blockers.length - b.blockers.length);

    return (
        <ServicePage title="Discharge Center" hospital={hospital} error={problem || error}>
            <h2>Ready to go home ({ready.length})</h2>
            <div className="service-table">
                <table>
                    <tbody>
                    {ready.map(patient => (
                        <tr key={patient.patient_id}>
                            <td className="patient-cell"><strong>{patient.name}</strong>Room {patient.room}, {patient.reason}</td>
                            <td>In hospital {formatDays(patient.days_in_hospital)}</td>
                            <td className="action-cell">
                                {confirming === patient.patient_id ? (
                                    <>
                                        <button className="table-button" disabled={isBusy}
                                                onClick={() => change(() => dischargePatient(patient.patient_id))}>
                                            Confirm discharge
                                        </button>
                                        <button className="table-button quiet" disabled={isBusy}
                                                onClick={() => setConfirming(null)}>
                                            Cancel
                                        </button>
                                    </>
                                ) : (
                                    <button className="table-button" disabled={isBusy}
                                            onClick={() => setConfirming(patient.patient_id)}>
                                        Discharge
                                    </button>
                                )}
                            </td>
                        </tr>
                    ))}
                    {ready.length === 0 && <tr><td>Nobody is ready right now.</td></tr>}
                    </tbody>
                </table>
            </div>

            <h2>Not ready yet ({waiting.length})</h2>
            <div className="service-table">
                <table>
                    <thead>
                    <tr>
                        <th>Patient</th>
                        <th>What is missing, and who can help</th>
                    </tr>
                    </thead>
                    <tbody>
                    {waiting.map(patient => (
                        <tr key={patient.patient_id}>
                            <td className="patient-cell"><strong>{patient.name}</strong>Room {patient.room}, {patient.reason}</td>
                            <td>
                                <ul className="blocker-list">
                                    {patient.blockers.map(blocker => (
                                        <li key={blocker.item_id || blocker.what}>
                                            <span>{blocker.what} <small>({blocker.role})</small></span>
                                            {blocker.item_id && (
                                                <button className="table-button quiet" disabled={isBusy}
                                                        aria-label={`Mark done: ${blocker.what}, ${patient.name}`}
                                                        onClick={() => change(() => finishItem(patient.patient_id, blocker.item_id))}>
                                                    Mark done
                                                </button>
                                            )}
                                        </li>
                                    ))}
                                </ul>
                            </td>
                        </tr>
                    ))}
                    </tbody>
                </table>
            </div>
        </ServicePage>
    );
}

export default DischargePage;
