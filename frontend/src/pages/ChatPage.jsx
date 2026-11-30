import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { MessageSquare, Send, User } from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { chatService, productService } from '../services/marketplaceService';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../context/WebSocketContext';

export default function ChatPage() {
  const { user } = useAuth();
  const { subscribe } = useWebSocket();
  const [searchParams] = useSearchParams();
  const initialUserId = searchParams.get('userId');

  const [conversations, setConversations] = useState([]);
  const [selectedUserId, setSelectedUserId] = useState(initialUserId || '');
  const [selectedUserInfo, setSelectedUserInfo] = useState(null);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');

  const loadConversations = useCallback(async () => {
    try {
      const data = await chatService.conversations();
      setConversations(data);
    } catch {
      // ignore
    }
  }, []);

  const loadMessages = useCallback(async (uid) => {
    if (!uid) return;
    try {
      const [msgs, pub] = await Promise.all([
        chatService.messages(uid),
        productService.getPublicUser(uid).catch(() => null),
      ]);
      setMessages(msgs);
      if (pub) setSelectedUserInfo(pub);
      loadConversations();
    } catch {
      toast.error('Failed to load messages.');
    }
  }, [loadConversations]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    if (selectedUserId) loadMessages(selectedUserId);
  }, [selectedUserId, loadMessages]);

  useEffect(() => {
    return subscribe('chat_message', (payload) => {
      const msg = payload?.message;
      if (!msg) return;
      if (msg.sender_id === selectedUserId || msg.receiver_id === selectedUserId) {
        setMessages((prev) => [...prev, msg]);
      }
      loadConversations();
    });
  }, [subscribe, selectedUserId, loadConversations]);

  const handleSend = async (e) => {
    e.preventDefault();
    if (!text.trim() || !selectedUserId) return;
    const content = text.trim();
    setText('');
    try {
      const sent = await chatService.send({
        receiver_id: selectedUserId,
        message: content,
      });
      setMessages((prev) => [...prev, sent]);
      loadConversations();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to send message.');
    }
  };

  return (
    <SidebarLayout>
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <MessageSquare className="w-6 h-6 text-agri-600" />
          Direct Farmer-Buyer Messages
        </h1>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 h-[560px]">
          {/* Conversations List */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-3 overflow-y-auto">
            <div className="text-xs font-bold uppercase text-slate-500 px-2 py-2">
              Conversations
            </div>
            {conversations.length === 0 ? (
              <p className="text-xs text-slate-500 p-3">
                No conversations yet. Click &ldquo;Chat with Farmer&rdquo; on any crop listing to start messaging.
              </p>
            ) : (
              <div className="space-y-1">
                {conversations.map((c) => (
                  <button
                    key={c.user_id}
                    onClick={() => setSelectedUserId(c.user_id)}
                    className={`w-full text-left p-3 rounded-xl flex items-center justify-between gap-2 transition ${
                      selectedUserId === c.user_id
                        ? 'bg-agri-100 text-agri-900'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-800'
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="font-bold text-sm truncate">{c.full_name}</div>
                      <div className="text-xs text-slate-500 truncate">
                        {c.last_message}
                      </div>
                    </div>
                    {c.unread_count > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-agri-600 text-white text-[10px] font-bold">
                        {c.unread_count}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Active Chat Pane */}
          <div className="md:col-span-2 bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 flex flex-col overflow-hidden">
            {!selectedUserId ? (
              <div className="flex-1 flex flex-col items-center justify-center text-slate-400 p-6 text-center">
                <MessageSquare className="w-10 h-10 mb-2" />
                <p className="text-sm">Select a conversation to view real-time messages</p>
              </div>
            ) : (
              <>
                <div className="px-4 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center gap-3">
                  <div className="w-9 h-9 rounded-full bg-agri-100 text-agri-700 flex items-center justify-center">
                    <User className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="font-bold text-sm">
                      {selectedUserInfo?.business_name ||
                        selectedUserInfo?.full_name ||
                        'Chat Partner'}
                    </div>
                    <div className="text-[11px] text-slate-500 capitalize">
                      {selectedUserInfo?.role || ''}
                    </div>
                  </div>
                </div>

                <div className="flex-1 overflow-y-auto p-4 space-y-2.5">
                  {messages.length === 0 ? (
                    <p className="text-xs text-slate-400 text-center mt-8">
                      No messages yet. Say hello!
                    </p>
                  ) : (
                    messages.map((m) => {
                      const mine = m.sender_id === user?.id;
                      return (
                        <div
                          key={m.id}
                          className={`max-w-[75%] px-3.5 py-2 rounded-2xl text-sm ${
                            mine
                              ? 'ml-auto agri-gradient text-white'
                              : 'mr-auto bg-slate-100 dark:bg-slate-800'
                          }`}
                        >
                          <div>{m.message}</div>
                          <div className="text-[10px] opacity-70 mt-1">
                            {new Date(m.created_at).toLocaleTimeString()}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>

                <form
                  onSubmit={handleSend}
                  className="p-3 border-t border-slate-100 dark:border-slate-800 flex gap-2"
                >
                  <input
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    placeholder="Type a message..."
                    className="flex-1 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800 text-sm outline-none"
                  />
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-xl text-white agri-gradient font-semibold inline-flex items-center gap-1.5"
                  >
                    <Send className="w-4 h-4" />
                  </button>
                </form>
              </>
            )}
          </div>
        </div>
      </div>
    </SidebarLayout>
  );
}
