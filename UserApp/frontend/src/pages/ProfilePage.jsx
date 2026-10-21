import { useState, useEffect } from 'react'
import { toast } from 'react-hot-toast'
import { CheckCircle2, AlertCircle, Smartphone, Send, KeyRound, User, Save } from 'lucide-react'
import { updateProfile } from '../api/auth'
import { updateNumber, sendOtp, confirmOtp } from '../api/verify'
import { useAuth } from '../context/AuthContext'
import clsx from 'clsx'

export default function ProfilePage() {
  const { user, refresh } = useAuth()

  // Profile form
  const [name,      setName]      = useState(user?.name ?? '')
  const [savingName, setSavingName] = useState(false)

  // WhatsApp form
  const [phone,     setPhone]     = useState(user?.whatsapp_number ?? '')
  const [otp,       setOtp]       = useState('')
  const [otpSent,   setOtpSent]   = useState(false)
  const [savingPhone, setSavingPhone] = useState(false)
  const [sendingOtp,  setSendingOtp]  = useState(false)
  const [verifying,   setVerifying]   = useState(false)

  useEffect(() => {
    if (user) {
      setName(user.name)
      setPhone(user.whatsapp_number ?? '')
    }
  }, [user])

  const handleSaveName = async () => {
    if (!name.trim()) return
    setSavingName(true)
    try {
      await updateProfile(name)
      await refresh()
      toast.success('Name updated.')
    } catch {
      toast.error('Failed to update name.')
    } finally {
      setSavingName(false)
    }
  }

  const handleSavePhone = async () => {
    if (!phone.trim()) return
    setSavingPhone(true)
    try {
      const res = await updateNumber(phone)
      await refresh()
      toast.success('Number saved. Now verify it.')
      setPhone(res.data.whatsapp_number)
      setOtpSent(false)
      setOtp('')
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Failed to save number.')
    } finally {
      setSavingPhone(false)
    }
  }

  const handleSendOtp = async () => {
    setSendingOtp(true)
    try {
      await sendOtp()
      setOtpSent(true)
      toast.success('OTP sent to your WhatsApp!')
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Failed to send OTP.')
    } finally {
      setSendingOtp(false)
    }
  }

  const handleVerify = async () => {
    if (!otp.trim()) return
    setVerifying(true)
    try {
      await confirmOtp(otp)
      await refresh()
      setOtpSent(false)
      setOtp('')
      toast.success('WhatsApp verified! You will now receive alerts.')
    } catch (err) {
      toast.error(err.response?.data?.detail ?? 'Incorrect OTP.')
    } finally {
      setVerifying(false)
    }
  }

  return (
    <div className="max-w-lg mx-auto space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-dark-50">Profile & Settings</h2>
        <p className="text-sm text-dark-400 mt-1">
          Manage your account and WhatsApp alert number.
        </p>
      </div>

      {/* Profile */}
      <div className="card space-y-4">
        <h3 className="text-sm font-semibold text-dark-300 flex items-center gap-2">
          <User size={15} /> Account Details
        </h3>

        <div>
          <label className="label">Display Name</label>
          <input
            className="input"
            value={name}
            onChange={e => setName(e.target.value)}
          />
        </div>

        <div>
          <label className="label">Email</label>
          <input className="input opacity-60 cursor-not-allowed" value={user?.email ?? ''} readOnly />
          <p className="text-xs text-dark-500 mt-1">Email cannot be changed.</p>
        </div>

        <button
          onClick={handleSaveName}
          disabled={savingName || !name.trim() || name === user?.name}
          className="btn-primary flex items-center gap-2"
        >
          {savingName
            ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            : <Save size={15} />}
          Save Name
        </button>
      </div>

      {/* WhatsApp */}
      <div className="card space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-dark-300 flex items-center gap-2">
            <Smartphone size={15} /> WhatsApp Alerts
          </h3>
          {user?.is_verified
            ? <span className="flex items-center gap-1.5 text-xs text-brand-400 bg-brand-900/20 px-2.5 py-1 rounded-full border border-brand-700/30">
                <CheckCircle2 size={12} /> Verified
              </span>
            : <span className="flex items-center gap-1.5 text-xs text-amber-400 bg-amber-900/20 px-2.5 py-1 rounded-full border border-amber-700/30">
                <AlertCircle size={12} /> Not verified
              </span>
          }
        </div>

        <p className="text-xs text-dark-400">
          Enter your WhatsApp number in international format (e.g. <code className="text-dark-300">+917619109684</code>).
          We'll send a 6-digit OTP to verify it.
        </p>

        {/* Number input */}
        <div>
          <label className="label">WhatsApp Number</label>
          <div className="flex gap-2">
            <input
              className="input flex-1"
              placeholder="+91XXXXXXXXXX"
              value={phone}
              onChange={e => setPhone(e.target.value)}
            />
            <button
              onClick={handleSavePhone}
              disabled={savingPhone || !phone.trim()}
              className="btn-secondary flex items-center gap-1.5 whitespace-nowrap"
            >
              {savingPhone
                ? <div className="w-4 h-4 border-2 border-dark-400 border-t-dark-100 rounded-full animate-spin" />
                : <Save size={14} />}
              Save
            </button>
          </div>
        </div>

        {/* Verify flow */}
        {user?.whatsapp_number && !user?.is_verified && (
          <div className="space-y-3 pt-2 border-t border-dark-700">
            <p className="text-xs text-dark-400">
              Number saved. Send an OTP to verify your WhatsApp.
            </p>

            <button
              onClick={handleSendOtp}
              disabled={sendingOtp}
              className="btn-secondary flex items-center gap-2 text-sm"
            >
              {sendingOtp
                ? <div className="w-4 h-4 border-2 border-dark-400 border-t-dark-100 rounded-full animate-spin" />
                : <Send size={14} />}
              {otpSent ? 'Resend OTP' : 'Send OTP'}
            </button>

            {otpSent && (
              <div className="space-y-2 animate-fade-in">
                <label className="label">Enter OTP</label>
                <div className="flex gap-2">
                  <input
                    className="input flex-1 font-mono tracking-widest text-center text-lg"
                    placeholder="• • • • • •"
                    maxLength={6}
                    value={otp}
                    onChange={e => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  />
                  <button
                    onClick={handleVerify}
                    disabled={verifying || otp.length !== 6}
                    className="btn-primary flex items-center gap-1.5 whitespace-nowrap"
                  >
                    {verifying
                      ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      : <KeyRound size={14} />}
                    Verify
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {user?.is_verified && (
          <div className="flex items-center gap-2 text-sm text-brand-400 bg-brand-900/20 px-3 py-2 rounded-lg border border-brand-700/30">
            <CheckCircle2 size={16} />
            <span>WhatsApp alerts are active. You'll receive alerts on <strong>{user.whatsapp_number}</strong>.</span>
          </div>
        )}
      </div>

      {/* Info box */}
      <div className="card bg-dark-800/50">
        <h4 className="text-xs font-semibold text-dark-400 uppercase tracking-wide mb-2">How alerts work</h4>
        <ul className="space-y-1.5 text-xs text-dark-400">
          <li>• The server scans 1000+ NSE tickers every 15-minute candle.</li>
          <li>• Your active strategies are evaluated on each scan cycle.</li>
          <li>• When conditions match, you receive a WhatsApp message instantly.</li>
          <li>• Each strategy fires once per session per ticker to avoid spam.</li>
          <li>• The backend runs independently — you don't need to keep this page open.</li>
        </ul>
      </div>
    </div>
  )
}
