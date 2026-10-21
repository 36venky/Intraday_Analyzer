import api from './client'

export const updateNumber  = (whatsapp_number) => api.patch('/verify/number', { whatsapp_number })
export const sendOtp       = ()                => api.post('/verify/send')
export const confirmOtp    = (otp)             => api.post('/verify/confirm', { otp })
