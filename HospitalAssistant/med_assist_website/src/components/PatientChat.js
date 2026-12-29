import React, {useEffect, useRef, useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {sendChatMessage} from '../api/patientApi';

const FIRST_QUESTION = "What's the patient's vitals, information and clinical summary?";
const HISTORY_LENGTH = 20;

/**
 * The conversation about one patient. Give it key={patient id}, so a late
 * answer about one patient can never show up under another.
 */
function PatientChat({patient, language, assistantNote, messages, onMessages}) {
    const [draft, setDraft] = useState(messages.length ? '' : FIRST_QUESTION);
    const [isSending, setIsSending] = useState(false);
    const list = useRef(null);

    useEffect(() => {
        if (list.current) list.current.scrollTop = list.current.scrollHeight;
    }, [messages, isSending]);

    const send = async () => {
        const text = draft.trim();
        if (!text || isSending) return;
        const history = messages
            .filter(m => m.sender !== 'system')
            .slice(-HISTORY_LENGTH)
            .map(m => ({role: m.sender === 'user' ? 'user' : 'assistant', text: m.text}));

        onMessages([{sender: 'user', text}]);
        setDraft('');
        setIsSending(true);
        try {
            const {reply} = await sendChatMessage({patientId: patient.patient_id, message: text, language, history});
            onMessages([{sender: 'bot', text: reply}]);
        } catch (problem) {
            onMessages([{sender: 'system', text: problem.message}]);
        } finally {
            setIsSending(false);
        }
    };

    return (
        <div className="chat-module-container">
            <h3 style={{fontSize: '1.8em', backgroundColor: '#f0f0f0', color: '#003b5e'}}>
                Chat with an AI assistant about {patient.name} (Room: {patient.room})
            </h3>
            <div className="chat-messages-container" ref={list}>
                <div className="chat-message system"><p>{assistantNote}</p></div>
                {messages.map((message, index) => (
                    <div key={index} className={`chat-message ${message.sender}`} dir="auto">
                        {message.sender === 'bot'
                            ? <div className="markdown-message"><ReactMarkdown>{message.text}</ReactMarkdown></div>
                            : <p style={{fontSize: '1.2em'}}>{message.text}</p>}
                    </div>
                ))}
            </div>
            <div className="chat-input-area">
                <input
                    type="text"
                    dir="auto"
                    value={draft}
                    onChange={event => setDraft(event.target.value)}
                    onKeyDown={event => event.key === 'Enter' && !event.nativeEvent.isComposing && send()}
                    placeholder="Type your message..."
                    aria-label="Your message"
                    maxLength={4000}
                />
                <button onClick={send} disabled={isSending || !draft.trim()}>
                    {isSending ? 'Sending...' : 'Send'}
                </button>
            </div>
        </div>
    );
}

export default PatientChat;
