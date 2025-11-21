export type ChatRole = 'user' | 'assistant';

export interface ChatMessage {
	id: string;
	role: ChatRole;
	content: string;
	timestamp: string;
	status: 'complete' | 'streaming';
}

export interface ModelInfo {
	id: string;
	path: string;
	isDefault: boolean;
	isLoaded: boolean;
	numThreads: number;
	maxTokens: number;
	updatedAt: string;
}

export interface OTAStatus {
	enabled: boolean;
	currentVersion: string;
	availableVersion: string | null;
	lastCheckedAt: string | null;
	releaseNotes: string | null;
	downloaded: boolean;
	status: string;
}

export interface ApiKeysState {
	openai: string;
	groq: string;
	axis: string;
	updatedAt: string | null;
}

export interface LogLine {
	id: string;
	level: 'INFO' | 'WARN' | 'ERROR' | 'DEBUG';
	message: string;
	timestamp: string;
}
