"use client";

import { FormEvent, useMemo, useState } from "react";
import { api } from "../lib/api";
import type { ChatTicket, Message, TicketRow } from "../lib/types";

function newChatId() {
  return `chat-${Math.random().toString(36).slice(2, 10)}`;
}

function safeText(value: unknown) {
  return typeof value === "string" ? value : "";
}

export default function HomePage() {
  const [customerId, setCustomerId] = useState("");
  const [last4, setLast4] = useState("");
  const [token, setToken] = useState<string | null>(null);
  const [customerName, setCustomerName] = useState("");
  const [loggedInCustomerId, setLoggedInCustomerId] = useState("");
  const [chatId, setChatId] = useState(newChatId());
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [showTickets, setShowTickets] = useState(false);
  const [loginError, setLoginError] = useState("");
  const [chatError, setChatError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loadingTickets, setLoadingTickets] = useState(false);

  const isLoggedIn = Boolean(token);

  const canSend = useMemo(() => {
    return isLoggedIn && !busy && message.trim().length > 0;
  }, [isLoggedIn, busy, message]);

  async function handleLogin(event: FormEvent) {
    event.preventDefault();
    setLoginError("");
    setChatError("");
    try {
      const data = await api.login(customerId.trim(), last4.trim());
      setToken(data.token);
      setCustomerName(data.name);
      setLoggedInCustomerId(data.customer_id);
      setChatId(newChatId());
      setMessages([]);
      setTickets([]);
      setShowTickets(false);
      setMessage("");
    } catch (err) {
      const e = err as Error & { status?: number };
      setLoginError(e.message || "Wrong customer ID or digits.");
    }
  }

  async function handleLogout() {
    if (token) {
      try {
        await api.logout(token);
      } catch {
        // ignore network/logout errors; local session is still forgotten
      }
    }
    setToken(null);
    setCustomerName("");
    setLoggedInCustomerId("");
    setChatId(newChatId());
    setMessages([]);
    setTickets([]);
    setShowTickets(false);
    setMessage("");
    setChatError("");
    setLoginError("");
    setLast4("");
    // keep customerId empty for privacy on shared devices
    setCustomerId("");
  }

  function handleNewChat() {
    setChatId(newChatId());
    setMessages([]);
    setMessage("");
    setChatError("");
    setShowTickets(false);
  }

  async function refreshTickets(activeToken = token) {
    if (!activeToken) return;
    setLoadingTickets(true);
    try {
      const data = await api.getTickets(activeToken);
      setTickets(Array.isArray(data.tickets) ? data.tickets : []);
    } catch (err) {
      const e = err as Error & { status?: number };
      if (e.status === 401) {
        await handleLogout();
        setLoginError("Your session expired. Please log in again.");
      } else {
        setChatError(e.message || "Could not load tickets.");
      }
    } finally {
      setLoadingTickets(false);
    }
  }

  async function handleSend(event?: FormEvent, forcedMessage?: string) {
    event?.preventDefault();
    const text = (forcedMessage ?? message).trim();
    if (!token || !text || busy) return;

    setChatError("");
    setBusy(true);
    setMessages((prev) => [...prev, { role: "user", text }]);
    if (!forcedMessage) setMessage("");

    try {
      const data = await api.chat(token, chatId, text);
      const ticket: ChatTicket | null = data.ticket ?? null;
      const assistant: Message = {
        role: "assistant",
        text: safeText(data.reply),
        sources: Array.isArray(data.sources) ? data.sources : [],
        ticket,
      };
      setMessages((prev) => [...prev, assistant]);
      if (ticket) {
        // refresh tickets list so My tickets shows latest status/staff reply later
        void refreshTickets(token);
      }
    } catch (err) {
      const e = err as Error & { status?: number };
      if (e.status === 401) {
        await handleLogout();
        setLoginError("Your session expired. Please log in again.");
        return;
      }
      const detail = e.message || "Sorry, something went wrong. Please try again.";
      setChatError(detail);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            e.status === 429
              ? detail
              : "Sorry, something went wrong on our side. You can try again or use Talk to a person.",
          sources: [],
          ticket: null,
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function handleTalkToPerson() {
    if (!token || busy) return;
    await handleSend(undefined, "Talk to a person");
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">QuickBasket</p>
          <h1>Customer Support Chat</h1>
          <p className="subtle">Help with orders, refunds, delivery, and account questions.</p>
        </div>
        <div className="session-actions">
          {isLoggedIn && (
            <>
              <button type="button" className="secondary" onClick={handleNewChat} disabled={busy}>
                New chat
              </button>
              <button type="button" className="secondary" onClick={handleLogout} disabled={busy}>
                Log out
              </button>
            </>
          )}
        </div>
      </header>

      {!isLoggedIn ? (
        <section className="card" aria-labelledby="login-title">
          <h2 id="login-title">Log in</h2>
          <p className="subtle">Enter your customer ID and the last 4 phone digits to continue.</p>
          <form id="login-form" onSubmit={handleLogin} noValidate>
            <label htmlFor="customer-id">Customer ID</label>
            <input
              id="customer-id"
              name="customer_id"
              type="text"
              autoComplete="username"
              placeholder="Customer ID"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              required
            />

            <label htmlFor="last4">Last 4 phone digits</label>
            <input
              id="last4"
              name="last4"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              maxLength={4}
              placeholder="1234"
              value={last4}
              onChange={(e) => setLast4(e.target.value)}
              required
            />

            <p id="login-error" className="error" role="alert" aria-live="polite">
              {loginError}
            </p>
            <button id="login-btn" type="submit">Log in</button>
          </form>
          <p className="hint">Use the customer ID and last 4 digits of the phone number on your account.</p>
        </section>
      ) : (
        <>
          <section className="card chat-screen" aria-labelledby="chat-title">
            <div className="chat-header">
              <div>
                <h2 id="chat-title">Chat</h2>
                <p id="customer-label" className="subtle">
                  {customerName} ({loggedInCustomerId})
                </p>
              </div>
              <div className="chat-header-actions">
                <button
                  id="my-tickets-btn"
                  type="button"
                  className="secondary"
                  onClick={async () => {
                    const next = !showTickets;
                    setShowTickets(next);
                    if (next) await refreshTickets();
                  }}
                >
                  My tickets
                </button>
                <button
                  id="talk-person-btn"
                  type="button"
                  className="secondary"
                  onClick={handleTalkToPerson}
                  disabled={busy}
                >
                  Talk to a person
                </button>
              </div>
            </div>

            <div id="conversation" className="conversation" aria-label="Conversation messages">
              {messages.length === 0 ? (
                <p className="subtle empty-chat">Ask a question to get started. Answers from the help center will show their source.</p>
              ) : (
                messages.map((msg, index) => (
                  <div key={`${msg.role}-${index}`} className={`message ${msg.role}`}>
                    <div className="message-role">{msg.role === "user" ? "You" : "QuickBasket"}</div>
                    <div className="message-text">{msg.text}</div>

                    {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
                      <div className="message-meta sources">
                        <strong>Sources</strong>
                        <ul>
                          {msg.sources.map((source, sourceIndex) => (
                            <li key={`${source}-${sourceIndex}`}>{source}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {msg.role === "assistant" && msg.ticket && msg.ticket.ticket_id && (
                      <div className="ticket-pill">
                        Ticket {msg.ticket.ticket_id} ({msg.ticket.status})
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>

            <p id="typing-indicator" className={`typing ${busy ? "" : "hidden"}`} aria-live="polite">
              {busy ? "typing..." : ""}
            </p>

            <form id="chat-form" className="chat-form" onSubmit={(e) => void handleSend(e)}>
              <label className="sr-only" htmlFor="message-input">Message</label>
              <textarea
                id="message-input"
                rows={3}
                placeholder="Type your message..."
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                disabled={busy}
                required
              />
              <div className="chat-form-row">
                <p id="chat-error" className="error" role="alert" aria-live="polite">
                  {chatError}
                </p>
                <button id="send-btn" type="submit" disabled={!canSend}>
                  Send
                </button>
              </div>
            </form>
          </section>

          {showTickets && (
            <section id="tickets-panel" className="card" aria-labelledby="tickets-title">
              <div className="chat-header">
                <h2 id="tickets-title">My tickets</h2>
                <button id="close-tickets-btn" type="button" className="secondary" onClick={() => setShowTickets(false)}>
                  Close
                </button>
              </div>
              {loadingTickets ? (
                <p className="subtle">Loading tickets...</p>
              ) : tickets.length === 0 ? (
                <div id="tickets-empty" className="subtle">No tickets yet.</div>
              ) : (
                <div id="tickets-list" className="tickets-list">
                  {tickets.map((ticket) => (
                    <article key={ticket.ticket_id} className="ticket-card">
                      <div className="ticket-card-top">
                        <strong>{ticket.ticket_id}</strong>
                        <span className="ticket-status">{ticket.status}</span>
                      </div>
                      <p className="ticket-summary">{ticket.summary}</p>
                      {ticket.order_id ? <p className="subtle">Order: {ticket.order_id}</p> : null}
                      <p className="ticket-reply">
                        <strong>Staff reply:</strong> {ticket.staff_reply ? ticket.staff_reply : "No reply yet."}
                      </p>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}
        </>
      )}
    </main>
  );
}
