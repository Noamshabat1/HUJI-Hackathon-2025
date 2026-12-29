import React from 'react';
import {formatDays, formatTime} from '../utils/format';

function Line({label, children}) {
    return (
        <div className="summary-line">
            <span className="summary-label">{label}: </span>
            <span className="summary-value">{children}</span>
        </div>
    );
}

/** `items` is null when nobody recorded it, which is not the same as an empty list. */
function ListSection({title, items, empty}) {
    return (
        <>
            <h4>{title}:</h4>
            <div className="summary-section">
                {items?.length > 0 ? (
                    <ul className="summary-list">
                        {items.map(item => <li key={item} className="summary-list-item">{item}</li>)}
                    </ul>
                ) : (
                    <div className="summary-line">
                        <span className="summary-value">{items ? empty : 'Not recorded.'}</span>
                    </div>
                )}
            </div>
        </>
    );
}

function PatientMedicalSummary({patient}) {
    const social = patient.social_profile;
    return (
        <div className="medical-summary-container">
            <h3>Patient Overview</h3>
            <div className="summary-section">
                <Line label="Age">{patient.age}</Line>
                <Line label="Preferred Language">{patient.preferred_language}</Line>
                <Line label="In hospital">{formatDays(patient.days_in_hospital)}</Line>
                <Line label="Risk Score">{patient.risk_score.toFixed(2)}</Line>
            </div>

            <ListSection title="Allergies" items={patient.allergies} empty="No known allergies."/>
            <ListSection title="Current Medications" items={patient.medications} empty="No current medications."/>
            <ListSection title="Medical Conditions" items={patient.conditions} empty="No medical conditions."/>
            <ListSection title="Appointments" empty="No appointments."
                         items={patient.appointments.map(a => `${a.what}, ${formatTime(a.time)}`)}/>

            <h4>Social Profile:</h4>
            <div className="summary-section">
                <Line label="Living Situation">{social.living_situation}</Line>
                <Line label="Caregiver Available">{social.caregiver_available ? 'Yes' : 'No'}</Line>
                <Line label="Home Address">{social.home_address}</Line>
                <Line label="Support Contacts">{social.support_contacts.join(', ') || 'No contacts listed.'}</Line>
            </div>
        </div>
    );
}

export default PatientMedicalSummary;
