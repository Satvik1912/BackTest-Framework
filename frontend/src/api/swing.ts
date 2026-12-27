import apiClient from "./client"

export type SwingIndex = "nifty50" | "next50" | "nifty100" | "midcap150" | "smallcap250" | "nifty500"

export interface SwingSetup {
  key: string
  name: string
  description: string
  watchOnly: boolean
}

export type SwingVerdict = "BUY" | "WATCH" | "DONT_BUY"

export interface SwingStock {
  symbol: string
  name: string
  industry: string
  verdict: SwingVerdict
  reason: string
  setups: string[]
  barDate: string
  close: number
  triggerLevel: number | null
  entryPrice: number | null
  stopLoss: number | null
  targetPrice: number | null
  volumeX: number | null
  relativeStrength: number | null
  turnoverCr: number | null
}

export interface SwingScan {
  index: SwingIndex
  status: "IDLE" | "RUNNING" | "DONE" | "FAILED"
  total: number
  processed: number
  asOfBar: string | null
  finishedAt: string | null
  refreshAfter: string | null
  usedSavedList: boolean
  errorMessage: string | null
  failures: { symbol: string; reason: string }[]
  stocks: SwingStock[]
}

export const getSwingSetups = async (): Promise<SwingSetup[]> => {
  const response = await apiClient.get<SwingSetup[]>("/api/swing/setups")
  return response.data
}

export const getSwingScan = async (index: SwingIndex): Promise<SwingScan> => {
  const response = await apiClient.get<SwingScan>("/api/swing/scan", { params: { index } })
  return response.data
}

export const startSwingScan = async (index: SwingIndex): Promise<SwingScan> => {
  const response = await apiClient.post<SwingScan>("/api/swing/scan", { index })
  return response.data
}
