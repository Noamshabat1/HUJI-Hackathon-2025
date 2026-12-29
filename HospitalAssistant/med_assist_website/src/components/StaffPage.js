import React from 'react';
import {useNavigate} from 'react-router-dom';
import {parseStaff} from '../api/patientApi';
import useHospital from '../hooks/useHospital';
import ServicePage from './ServicePage';

/** Everyone who is assigned to a patient, with their patients. Busiest first. */
export const groupByStaff = (wards) => {
    const staff = new Map();
    wards.forEach(ward => ward.patients.forEach(patient => patient.assigned_staff.forEach(text => {
        if (!staff.has(text)) staff.set(text, {...parseStaff(text), wards: new Set(), patients: []});
        staff.get(text).wards.add(ward.name);
        staff.get(text).patients.push(patient);
    })));
    return [...staff.values()].sort((a, b) =>
        b.patients.length - a.patients.length || a.name.localeCompare(b.name));
};

function StaffPage() {
    const navigate = useNavigate();
    const {hospital, error} = useHospital();
    return (
        <ServicePage title="Staff Overview" hospital={hospital} error={error}>
            <div className="service-table">
                <table>
                    <thead>
                    <tr>
                        <th>Name</th>
                        <th>Role</th>
                        <th>Ward</th>
                        <th>Patients</th>
                    </tr>
                    </thead>
                    <tbody>
                    {groupByStaff(hospital?.wards || []).map(person => (
                        <tr key={`${person.name} ${person.role}`}>
                            <td>{person.name}</td>
                            <td>{person.role}</td>
                            <td>{[...person.wards].join(', ')}</td>
                            <td className="service-links">
                                {person.patients.map(patient => (
                                    <button key={patient.patient_id} className="link-button"
                                            onClick={() => navigate(`/patients-status?patient=${patient.patient_id}`)}>
                                        {patient.name}{patient.status === 'urgent' && ' (urgent)'}
                                    </button>
                                ))}
                            </td>
                        </tr>
                    ))}
                    </tbody>
                </table>
            </div>
        </ServicePage>
    );
}

export default StaffPage;
