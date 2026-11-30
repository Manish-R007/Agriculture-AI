import React, { useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';
import { AlertCircle, Loader2, Mic, Square, Volume2, VolumeX } from 'lucide-react';
import { aiService } from '../../services/marketplaceService';
import { useLanguage } from '../../context/LanguageContext';

const SPOKEN_LANGUAGES = [
  ['en', 'English'],
  ['hi', 'Hindi'],
  ['bn', 'Bengali'],
  ['gu', 'Gujarati'],
  ['kn', 'Kannada'],
  ['mr', 'Marathi'],
  ['ta', 'Tamil'],
  ['te', 'Telugu'],
  ['ur', 'Urdu'],
];

const TRANSCRIBED_ONLY_LANGUAGES = [
  ['as', 'Assamese'],
  ['brx', 'Bodo'],
  ['ks', 'Kashmiri'],
  ['kok', 'Konkani'],
  ['ml', 'Malayalam'],
  ['ne', 'Nepali'],
  ['or', 'Odia'],
  ['pa', 'Punjabi'],
  ['sat', 'Santali'],
  ['sd', 'Sindhi'],
];

export default function VoiceAssistantPanel({ conversationId, onConversationUpdate }) {
  const { language, t } = useLanguage();
  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [turns, setTurns] = useState([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);
  const [speechLanguage, setSpeechLanguage] = useState(language === 'kn' ? 'kn' : 'en');

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);
  const streamRef = useRef(null);
  const audioContextRef = useRef(null);
  const monitorFrameRef = useRef(null);
  const recordingStartedAtRef = useRef(0);

  useEffect(() => {
    if (!recording) return undefined;
    const timer = window.setInterval(() => {
      setRecordingSeconds(Math.floor((Date.now() - recordingStartedAtRef.current) / 1000));
    }, 250);
    return () => window.clearInterval(timer);
  }, [recording]);

  useEffect(() => () => {
    if (monitorFrameRef.current != null) cancelAnimationFrame(monitorFrameRef.current);
    streamRef.current?.getTracks().forEach((track) => track.stop());
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close();
    }
    if (audioRef.current) audioRef.current.pause();
  }, []);

  const stopPlayback = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setSpeaking(false);
  };

  const stopMicrophoneMonitor = () => {
    if (monitorFrameRef.current != null) cancelAnimationFrame(monitorFrameRef.current);
    monitorFrameRef.current = null;
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close();
    }
    audioContextRef.current = null;
    setMicLevel(0);
  };

  const monitorMicrophone = (stream) => {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;
    try {
      const context = new AudioContextClass();
      const analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      context.resume().catch(() => {});
      context.createMediaStreamSource(stream).connect(analyser);
      audioContextRef.current = context;
      const samples = new Uint8Array(analyser.fftSize);
      let lastUpdate = 0;
      const sampleLevel = (timestamp) => {
        if (timestamp - lastUpdate >= 100) {
          analyser.getByteTimeDomainData(samples);
          let sumSquares = 0;
          for (const sample of samples) {
            const normalized = (sample - 128) / 128;
            sumSquares += normalized * normalized;
          }
          const rms = Math.sqrt(sumSquares / samples.length);
          setMicLevel(Math.min(100, Math.round(rms * 600)));
          lastUpdate = timestamp;
        }
        monitorFrameRef.current = requestAnimationFrame(sampleLevel);
      };
      monitorFrameRef.current = requestAnimationFrame(sampleLevel);
    } catch {
      // Recording continues if this browser cannot provide the audio meter.
    }
  };

  const sendVoiceTurn = async (audioBlob) => {
    setProcessing(true);
    setErrorMsg('');
    try {
      const response = await aiService.deepgramVoiceChat(audioBlob, conversationId, speechLanguage);
      setTurns((previous) => [
        ...previous,
        { role: 'user', text: response.user_text },
        { role: 'assistant', text: response.assistant_text },
      ]);
      onConversationUpdate?.(response.conversation_id);

      if (response.audio_base64) {
        const audio = new Audio(`data:${response.audio_mime_type || 'audio/mpeg'};base64,${response.audio_base64}`);
        audioRef.current = audio;
        audio.onplay = () => setSpeaking(true);
        audio.onended = () => setSpeaking(false);
        audio.onerror = () => setSpeaking(false);
        audio.play().catch(() => setSpeaking(false));
      } else if (response.tts_error) {
        toast.error(`Reply received, but speech playback failed: ${response.tts_error}`);
      }
    } catch (error) {
      const message = error.response?.data?.detail || 'Voice conversation request failed.';
      setErrorMsg(message);
      toast.error(message);
    } finally {
      setProcessing(false);
    }
  };

  const startRecording = async () => {
    setErrorMsg('');
    stopPlayback();
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setErrorMsg('Audio recording is not supported in this browser. Try a current version of Chrome or Edge.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          autoGainControl: true,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      streamRef.current = stream;
      const mimeType = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/mp4',
        'audio/ogg;codecs=opus',
      ].find((type) => MediaRecorder.isTypeSupported(type));
      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
      chunksRef.current = [];
      setRecordingSeconds(0);
      recordingStartedAtRef.current = Date.now();
      monitorMicrophone(stream);

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        setRecording(false);
        setRecordingSeconds(Math.ceil((Date.now() - recordingStartedAtRef.current) / 1000));
        stopMicrophoneMonitor();
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || chunksRef.current[0]?.type || 'audio/webm',
        });
        if (blob.size < 1000) {
          setErrorMsg(`Only ${blob.size} bytes were captured. Record a clear sentence for a few seconds and try again.`);
          return;
        }
        await sendVoiceTurn(blob);
      };

      mediaRecorderRef.current = recorder;
      recorder.start(500);
      setRecording(true);
    } catch {
      setErrorMsg('Microphone permission was denied or no microphone was detected.');
      toast.error('Please allow microphone access.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current?.state === 'recording') {
      mediaRecorderRef.current.stop();
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-agri-50 dark:bg-slate-800 border border-agri-200 dark:border-slate-700">
        <div className="text-xs space-y-0.5">
          <div className="font-bold text-slate-900 dark:text-white">
            Voice chat with Deepgram
          </div>
          <div className="text-slate-500">
            Deepgram transcribes your recording and reads the reply aloud in the language you choose.
          </div>
        </div>
        <label className="flex items-center gap-2 text-xs font-semibold">
          Voice language
          <select
            value={speechLanguage}
            onChange={(event) => setSpeechLanguage(event.target.value)}
            disabled={recording || processing}
            className="px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 dark:bg-slate-900"
          >
            <optgroup label="Transcribe and speak">
              {SPOKEN_LANGUAGES.map(([code, label]) => (
                <option key={code} value={code}>{label}</option>
              ))}
            </optgroup>
            <optgroup label="Transcribe only">
              {TRANSCRIBED_ONLY_LANGUAGES.map(([code, label]) => (
                <option key={code} value={code}>{label}</option>
              ))}
            </optgroup>
          </select>
        </label>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 text-red-700 dark:text-red-300 text-xs flex items-start gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      <p className="text-xs text-slate-500">
        Choose the language you will speak, record for a few seconds, then stop. Deepgram transcribes it and speaks the reply in that language. Assamese, Bodo, Kashmiri, Konkani, Malayalam, Nepali, Odia, Punjabi, Santali, and Sindhi are transcribed only, because Deepgram has no voice for them.
      </p>

      <div className="flex flex-col items-center justify-center py-6 gap-4 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-800">
        <button
          type="button"
          disabled={processing}
          onClick={recording ? stopRecording : startRecording}
          className={`w-20 h-20 rounded-full flex items-center justify-center text-white shadow-xl transition transform hover:scale-105 ${recording ? 'bg-red-600 animate-pulse' : 'agri-gradient'} disabled:opacity-50`}
          aria-label={recording ? 'Stop recording' : 'Start recording'}
        >
          {processing ? <Loader2 className="w-8 h-8 animate-spin" /> : recording ? <Square className="w-8 h-8" /> : <Mic className="w-8 h-8" />}
        </button>

        <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">
          {processing ? 'Transcribing with Deepgram and preparing the reply…' : recording ? `${t('ai.stop_recording')} (${recordingSeconds}s)` : t('ai.start_recording')}
        </div>

        {recording && (
          <div className="w-full max-w-sm px-4 text-center space-y-1.5">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Input level</span>
              <span>{micLevel < 3 ? 'No mic signal detected' : 'Microphone is picking up sound'}</span>
            </div>
            <div role="meter" aria-label="Microphone input level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={micLevel} className="h-2 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
              <div className={`h-full transition-[width] duration-100 ${micLevel < 3 ? 'bg-amber-500' : 'bg-green-500'}`} style={{ width: `${micLevel}%` }} />
            </div>
          </div>
        )}

        {speaking && (
          <button
            type="button"
            onClick={stopPlayback}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold hover:bg-amber-200"
          >
            <VolumeX className="w-4 h-4" /> Stop / Interrupt Audio
          </button>
        )}
      </div>

      {turns.length > 0 && (
        <div className="space-y-3 max-h-72 overflow-y-auto">
          {turns.map((turn, index) => (
            <div
              key={`${index}-${turn.role}`}
              className={`p-3.5 rounded-xl text-sm ${turn.role === 'user' ? 'bg-agri-600 text-white ml-8' : 'bg-slate-100 dark:bg-slate-800 mr-8'}`}
            >
              <div className="text-[10px] uppercase opacity-75 mb-1 flex items-center gap-1">
                {turn.role === 'user' ? 'You (transcribed speech)' : 'AgriConnect Voice AI'}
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
