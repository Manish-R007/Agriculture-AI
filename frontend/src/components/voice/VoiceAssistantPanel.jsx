import React, { useState, useRef, useEffect } from 'react';
import toast from 'react-hot-toast';
import { Mic, Square, Volume2, VolumeX, AlertCircle, Loader2 } from 'lucide-react';
import { aiService } from '../../services/marketplaceService';
import { useLanguage } from '../../context/LanguageContext';

export default function VoiceAssistantPanel({
  conversationId,
  onConversationUpdate,
}) {
  const { language, changeLanguage, t } = useLanguage();

  const [statusInfo, setStatusInfo] = useState(null);
  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [turns, setTurns] = useState([]);
  const [errorMsg, setErrorMsg] = useState('');

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);

  useEffect(() => {
    aiService
      .voiceStatus()
      .then(setStatusInfo)
      .catch(() => setStatusInfo({ elevenlabs_configured: false }));
  }, []);

  const stopPlayback = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      setSpeaking(false);
    }
  };

  const startRecording = async () => {
    setErrorMsg('');
    stopPlayback(); // allow interrupting assistant speech
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorMsg('Microphone capture is not supported in this browser.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        if (blob.size < 200) {
          setErrorMsg('Recording was too short. Please speak clearly.');
          return;
        }
        await sendVoiceTurn(blob);
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setErrorMsg('Microphone permission denied or no microphone detected.');
      toast.error('Please allow microphone access.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const sendVoiceTurn = async (audioBlob) => {
    setProcessing(true);
    setErrorMsg('');
    try {
      const res = await aiService.voiceConverse(audioBlob, language, conversationId);
      setTurns((prev) => [
        ...prev,
        { role: 'user', text: res.user_text },
        { role: 'assistant', text: res.assistant_text },
      ]);
      onConversationUpdate?.(res.conversation_id);

      if (res.audio_base64) {
        const audio = new Audio(`data:${res.audio_mime_type};base64,${res.audio_base64}`);
        audioRef.current = audio;
        audio.onplay = () => setSpeaking(true);
        audio.onended = () => setSpeaking(false);
        audio.onerror = () => setSpeaking(false);
        audio.play().catch(() => setSpeaking(false));
      } else if (res.tts_error) {
        toast.error(`Voice playback note: ${res.tts_error}`);
      }
    } catch (err) {
      const msg =
        err.response?.data?.detail || 'Voice conversation request failed.';
      setErrorMsg(msg);
      toast.error(msg);
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Status Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-agri-50 dark:bg-slate-800 border border-agri-200 dark:border-slate-700">
        <div className="text-xs space-y-0.5">
          <div className="font-bold text-slate-900 dark:text-white">
            ElevenLabs Voice Engine (Scribe STT + Multilingual TTS)
          </div>
          <div className="text-slate-500">
            Status:{' '}
            {statusInfo?.elevenlabs_configured ? (
              <span className="text-green-700 font-semibold">Ready</span>
            ) : (
              <span className="text-amber-600 font-semibold">
                API Key / Voice ID not set in backend/.env
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <label className="text-xs font-semibold">Voice Language:</label>
          <select
            value={language}
            onChange={(e) => changeLanguage(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-xs font-semibold"
          >
            <option value="en">English (eng)</option>
            <option value="kn">ಕನ್ನಡ Kannada (kan)</option>
          </select>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 text-red-700 dark:text-red-300 text-xs flex items-start gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Microphone Control */}
      <div className="flex flex-col items-center justify-center py-6 gap-4 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-800">
        <button
          type="button"
          disabled={processing}
          onClick={recording ? stopRecording : startRecording}
          className={`w-20 h-20 rounded-full flex items-center justify-center text-white shadow-xl transition transform hover:scale-105 ${
            recording
              ? 'bg-red-600 animate-pulse'
              : 'agri-gradient'
          } disabled:opacity-50`}
        >
          {processing ? (
            <Loader2 className="w-8 h-8 animate-spin" />
          ) : recording ? (
            <Square className="w-8 h-8" />
          ) : (
            <Mic className="w-8 h-8" />
          )}
        </button>

        <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">
          {processing
            ? 'Transcribing with ElevenLabs Scribe & thinking...'
            : recording
            ? `${t('ai.stop_recording')} (Recording...)`
            : t('ai.start_recording')}
        </div>

        {speaking && (
          <button
            type="button"
            onClick={stopPlayback}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold hover:bg-amber-200"
          >
            <VolumeX className="w-4 h-4" />
            Stop / Interrupt Audio
          </button>
        )}
      </div>

      {/* Transcript Turns */}
      {turns.length > 0 && (
        <div className="space-y-3 max-h-72 overflow-y-auto">
          {turns.map((turn, idx) => (
            <div
              key={idx}
              className={`p-3.5 rounded-xl text-sm ${
                turn.role === 'user'
                  ? 'bg-agri-600 text-white ml-8'
                  : 'bg-slate-100 dark:bg-slate-800 mr-8'
              }`}
            >
              <div className="text-[10px] uppercase opacity-75 mb-1 flex items-center gap-1">
                {turn.role === 'user' ? 'You (Recognized Speech)' : 'AgriConnect Voice AI'}
                {turn.role === 'assistant' && <Volume2 className="w-3 h-3" />}
              </div>
              <p className="whitespace-pre-wrap">{turn.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
