import React, {useCallback, useEffect, useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import './PatientsStatusPage.css';
import {fetchAssistant, parseStaff} from '../api/patientApi';
import useHospital from '../hooks/useHospital';
import PatientChat from './PatientChat';
import PatientMedicalSummary from './PatientMedicalSummary';
import VitalsForm from './VitalsForm';
import VitalsMonitor from './VitalsMonitor';

// The order of the list, and the color of each row
const STATUS = {
    urgent: {order: 1, className: 'status-urgent'},
    ready_for_discharge: {order: 2, className: 'status-ready'},
    pending: {order: 3, className: 'status-pending'},
};

const ASSISTANT_NOTES = {
    record: () => 'No AI is set up, so answers come straight from the patient\'s record.',
    ollama: model => `Answers by ${model}, running on this computer. Check important details in the record.`,
    gemini: model => `Answers by ${model} from Google. Check important details in the record.`,
};

const PANELS = [
    {id: 'record', title: 'Medical Record', icon: 'medical_record_icone.jpg'},
    {id: 'vitals', title: 'Vitals', icon: 'vitals_icone.jpg'},
];

const headingStyle = {backgroundColor: '#f0f0f0', color: '#003b5e'};

function PatientsStatusPage({language}) {
    const {patients, hospital, error, reload} = useHospital();
    const [searchParams, setSearchParams] = useSearchParams();
    const [openPanel, setOpenPanel] = useState(null);
    const [chats, setChats] = useState({}); // patient id -> messages
    const [assistantNote, setAssistantNote] = useState('');

    const selected = patients.find(p => p.patient_id === searchParams.get('patient'));

    useEffect(() => {
        document.title = "MedAssist AI - Patients Status";
        fetchAssistant()
            .then(({provider, model}) => setAssistantNote(ASSISTANT_NOTES[provider](model)))
            .catch(() => {}); // the page already says when the server can't be reached
    }, []);

    const addMessages = useCallback((patientId, added) => {
        setChats(all => ({...all, [patientId]: [...(all[patientId] || []), ...added]}));
    }, []);

    if (!hospital) {
        return error
            ? <div className="error-message-patients">{error}</div>
            : <div className="info-message-patients">Loading patient data...</div>;
    }

    const sorted = [...patients].sort((a, b) => STATUS[a.status].order - STATUS[b.status].order);
    const select = (patient) => setSearchParams({patient: patient.patient_id});

    return (
        <div className="patients-status-page-container">
            <div className="patients-list-sidebar">
                <h2 style={headingStyle}>Patient Overview</h2>
                {error && <p className="form-error" role="alert">{error}</p>}
                <div className="patients-table-scrollable">
                    <table>
                        <thead>
                        <tr>
                            <th>Room</th>
                            <th>Name</th>
                            <th>Reason</th>
                        </tr>
                        </thead>
                        <tbody>
                        {sorted.map(patient => (
                            <tr
                                key={patient.patient_id}
                                className={`${STATUS[patient.status].className} ${patient === selected ? 'selected-patient-row' : ''}`}
                                onClick={() => select(patient)}
                                onKeyDown={event => event.key === 'Enter' && select(patient)}
                                tabIndex={0}
                                aria-selected={patient === selected}
                            >
                                <td>{patient.room}</td>
                                <td>{patient.name}</td>
                                <td>{patient.reason}</td>
                            </tr>
                        ))}
                        </tbody>
                    </table>
                </div>
                <div className="status-key">
                    <span className="status-urgent">Urgent</span>
                    <span className="status-ready">Ready to go home</span>
                    <span className="status-pending">Not ready yet</span>
                </div>
            </div>

            <div className="main-content-area">
                {selected ? (
                    <>
                        <div className="middle-top-content">
                            <div className="assigned-staff-details">
                                <strong style={{fontSize: '2em', color: '#003b5e'}}>Assigned Staff:</strong>
                                <ul>
                                    {selected.assigned_staff.map(parseStaff).map(({name, role}) => (
                                        <li key={name}>{name}{role && ` (${role})`}</li>
                                    ))}
                                    {selected.assigned_staff.length === 0 && <li>Nobody yet</li>}
                                </ul>
                            </div>
                        </div>
                        <PatientChat
                            key={selected.patient_id}
                            patient={selected}
                            language={language}
                            assistantNote={assistantNote}
                            messages={chats[selected.patient_id] || []}
                            onMessages={added => addMessages(selected.patient_id, added)}
                        />
                    </>
                ) : (
                    <div className="placeholder-content-centered">
                        <h1>Patient Details & Chat</h1>
                        <p>Select a patient from the list to start a chat or see details.</p>
                    </div>
                )}
            </div>

            <div className="actions-panel-area">
                <h3 style={{...headingStyle, fontSize: '1.8em'}}>Further actions</h3>
                <div className="action-buttons-container">
                    {PANELS.map(({id, title, icon}) => (
                        <button key={id} className="action-button" disabled={!selected} aria-expanded={openPanel === id}
                                onClick={() => setOpenPanel(openPanel === id ? null : id)}>
                            <img src={`${process.env.PUBLIC_URL}/patient_status_page/${icon}`} alt=""/>
                            <span>{title}</span>
                        </button>
                    ))}
                </div>
                {selected && openPanel === 'record' && <PatientMedicalSummary patient={selected}/>}
                {selected && openPanel === 'vitals' && (
                    <div className="vitals-display-container">
                        <h4>Vitals for {selected.name}</h4>
                        <VitalsMonitor key={`monitor ${selected.patient_id}`} patient={selected}
                                       ranges={hospital.normal_ranges}/>
                        <VitalsForm key={`form ${selected.patient_id}`} patientId={selected.patient_id} onSaved={reload}/>
                    </div>
                )}
            </div>
        </div>
    );
}

export default PatientsStatusPage;
