// Everything the screens ask the server about patients.
import {request} from './request';

/** 'Dr. Levi (Surgeon)' -> {name: 'Dr. Levi', role: 'Surgeon'} */
export const parseStaff = (text) => {
    const match = text.match(/^(.*)\s\((.*)\)$/);
    return match ? {name: match[1], role: match[2]} : {name: text, role: ''};
};

const patientPath = (patientId) => `/patients/${encodeURIComponent(patientId)}`;

export const fetchHospital = () => request('/hospital');

export const fetchMonitor = (patientId) => request(`${patientPath(patientId)}/monitor`);

export const addVitals = (patientId, readings) =>
    request(`${patientPath(patientId)}/vitals`, {method: 'POST', body: readings});

export const finishItem = (patientId, itemId) =>
    request(`${patientPath(patientId)}/items/${encodeURIComponent(itemId)}/done`, {method: 'POST'});

export const dischargePatient = (patientId) => request(patientPath(patientId), {method: 'DELETE'});

export const fetchNotifications = () => request('/notifications');

export const markNotificationsRead = () => request('/notifications/read', {method: 'POST'});

export const fetchAssistant = () => request('/assistant');

export const sendChatMessage = ({patientId, message, language, history}) =>
    request('/chat', {method: 'POST', body: {patientId, message, language, history}});
