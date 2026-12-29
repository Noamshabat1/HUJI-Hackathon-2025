import React, {useCallback, useEffect, useRef, useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {fetchNotifications, markNotificationsRead} from '../api/patientApi';
import {formatTime} from '../utils/format';

const REFRESH_MS = 15000;

function Notifications() {
    const navigate = useNavigate();
    const [items, setItems] = useState([]);
    const [isOpen, setIsOpen] = useState(false);
    const panel = useRef(null);
    const unread = items.filter(item => !item.read).length;

    const load = useCallback(async () => {
        try {
            setItems(await fetchNotifications());
        } catch {
            // The page itself says when the server can't be reached
        }
    }, []);

    useEffect(() => {
        load();
        const timer = setInterval(load, REFRESH_MS);
        return () => clearInterval(timer);
    }, [load]);

    useEffect(() => {
        if (!isOpen) return undefined;
        const closeOutside = (event) => {
            if (!panel.current?.contains(event.target)) setIsOpen(false);
        };
        const closeOnEscape = (event) => event.key === 'Escape' && setIsOpen(false);
        document.addEventListener('mousedown', closeOutside);
        document.addEventListener('keydown', closeOnEscape);
        return () => {
            document.removeEventListener('mousedown', closeOutside);
            document.removeEventListener('keydown', closeOnEscape);
        };
    }, [isOpen]);

    const toggle = async () => {
        setIsOpen(open => !open);
        if (!isOpen && unread > 0) {
            await markNotificationsRead().catch(() => {});
            load();
        }
    };

    const openPatient = (item) => {
        setIsOpen(false);
        navigate(`/patients-status?patient=${encodeURIComponent(item.patient_id)}`);
    };

    return (
        <div className="notifications" ref={panel}>
            <button onClick={toggle} className="header-icon-button" aria-expanded={isOpen}
                    aria-label={unread ? `Notifications, ${unread} new` : 'Notifications'}>
                <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.7"
                     strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7 2.5 7h-17S6 15 6 9"/>
                    <path d="M10.3 20a2 2 0 0 0 3.4 0"/>
                </svg>
                {unread > 0 && <span className="notifications-count">{unread}</span>}
            </button>
            {isOpen && (
                <div className="notifications-panel">
                    {items.length === 0 && <p className="notifications-empty">Nothing new.</p>}
                    {items.map(item => (
                        <button key={item.notification_id} className="notifications-item"
                                onClick={() => openPatient(item)}>
                            <strong>{item.patient_name}, room {item.room}</strong>
                            <span>{item.message}</span>
                            <small>For: {item.role}, {formatTime(item.time)}</small>
                        </button>
                    ))}
                </div>
            )}
        </div>
    );
}

export default Notifications;
