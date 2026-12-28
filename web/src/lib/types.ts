export type LoginResponse = {
  token: string;
  customer_id: string;
  name: string;
};

export type ChatTicket = {
  ticket_id: string;
  status: string;
};

export type ChatResponse = {
  chat_id: string;
  reply: string;
  sources: string[];
  ticket: ChatTicket | null;
};

export type TicketRow = {
  ticket_id: string;
  status: string;
  summary: string;
  order_id?: string | null;
  staff_reply?: string | null;
};

export type Message = {
  role: "user" | "assistant";
  text: string;
  sources?: string[];
  ticket?: ChatTicket | null;
};
