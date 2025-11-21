import { writable } from 'svelte/store';
import type { ApiKeysState, ChatMessage, LogLine, ModelInfo, OTAStatus } from '$lib/types';

const uid = () =>
	typeof crypto !== 'undefined' && 'randomUUID' in crypto
		? crypto.randomUUID()
		: Math.random().toString(36).slice(2);

const nowISO = () => new Date().toISOString();

const mockChatHistory: ChatMessage[] = [
	{
		id: uid(),
		role: 'assistant',
		content:
			'Welcome to Axis One. You can ask me to run local evaluations, check runtime health or stage an OTA update. Select a model from the sidebar any time.',
		timestamp: nowISO(),
		status: 'complete'
	},
	{
		id: uid(),
		role: 'user',
		content: "What's loaded right now?",
		timestamp: nowISO(),
		status: 'complete'
	},
	{
		id: uid(),
		role: 'assistant',
		content:
			'`llama-3.2-8b-instruct` is active with a 2k context window. The 70B and vision variants are staged but not in memory.',
		timestamp: nowISO(),
		status: 'complete'
	}
];

const mockModels: ModelInfo[] = [
	{
		id: 'llama-3.2-8b-instruct',
		path: '/models/meta/Meta-Llama-3.2-8B-Instruct-Q4_K_M.gguf',
		isDefault: true,
		isLoaded: true,
		numThreads: 8,
		maxTokens: 2048,
		updatedAt: nowISO()
	},
	{
		id: 'llama-3.2-70b-instruct',
		path: '/models/meta/Meta-Llama-3.2-70B-Instruct-Q4_K_M.gguf',
		isDefault: false,
		isLoaded: false,
		numThreads: 22,
		maxTokens: 4096,
		updatedAt: nowISO()
	},
	{
		id: 'phi-3.5-mini-instruct',
		path: '/models/microsoft/Phi-3.5-mini-instruct-q4.gguf',
		isDefault: false,
		isLoaded: false,
		numThreads: 8,
		maxTokens: 1024,
		updatedAt: nowISO()
	}
];

const mockOTAStatus: OTAStatus = {
	enabled: true,
	currentVersion: '1.6.2',
	availableVersion: '1.7.0-rc2',
	lastCheckedAt: nowISO(),
	releaseNotes: 'Adds unified chat streaming plus registry telemetry controls.',
	downloaded: false,
	status: 'Ready to check for updates'
};

const initialApiKeys: ApiKeysState = {
	openai: 'sk-axis-admin-demo',
	groq: '',
	axis: '',
	updatedAt: null
};

const baseLogs: LogLine[] = [
	{
		id: uid(),
		level: 'INFO',
		message: '[runtime] Warmed llama-3.2-8b-instruct in 11.2s',
		timestamp: nowISO()
	},
	{
		id: uid(),
		level: 'INFO',
		message: '[ota] Channel stable reports 1.7.0-rc2',
		timestamp: nowISO()
	},
	{
		id: uid(),
		level: 'WARN',
		message: '[registry] phi-3.5-mini is staged but not verified',
		timestamp: nowISO()
	}
];

export const chatMessages = writable<ChatMessage[]>(mockChatHistory);
export const modelInventory = writable<ModelInfo[]>(mockModels);
export const otaStatus = writable<OTAStatus>(mockOTAStatus);
export const apiKeys = writable<ApiKeysState>(initialApiKeys);
export const logLines = writable<LogLine[]>(baseLogs);

const assistantFragments = [
	'Axis One heard you 👍',
	'I built a synthetic completion so you can see the streaming UI.',
	'When the backend hooks are ready this will proxy to `/v1/chat/completions`.',
	'You can already stage OTA updates or load models from the settings tab.'
];

const appendLog = (message: string, level: LogLine['level'] = 'INFO') => {
	logLines.update((entries) => [
		{
			id: uid(),
			level,
			message,
			timestamp: nowISO()
		},
		...entries
	]);
};

export const sendMockMessage = async (content: string): Promise<void> => {
	const userMessage: ChatMessage = {
		id: uid(),
		role: 'user',
		content,
		timestamp: nowISO(),
		status: 'complete'
	};
	chatMessages.update((messages) => [...messages, userMessage]);

	const assistantId = uid();
	const streamingMessage: ChatMessage = {
		id: assistantId,
		role: 'assistant',
		content: '',
		timestamp: nowISO(),
		status: 'streaming'
	};

	chatMessages.update((messages) => [...messages, streamingMessage]);

	for (const fragment of assistantFragments) {
		await new Promise((resolve) => setTimeout(resolve, 600));
		chatMessages.update((messages) =>
			messages.map((message) =>
				message.id === assistantId
					? {
							...message,
							content: `${message.content}${message.content ? ' ' : ''}${fragment}`,
							status: fragment === assistantFragments[assistantFragments.length - 1] ? 'complete' : 'streaming'
						}
					: message
			)
		);
	}

	appendLog(`[chat] generated demo response for "${content.slice(0, 32)}..."`);
};

export const performModelAction = (modelId: string, action: 'load' | 'unload'): void => {
	modelInventory.update((models) =>
		models.map((model) =>
			model.id === modelId
				? {
						...model,
						isLoaded: action === 'load',
						updatedAt: nowISO()
					}
				: model
		)
	);
	appendLog(`[models] ${action} ${modelId}`);
};

export const setDefaultModel = (modelId: string): void => {
	modelInventory.update((models) =>
		models.map((model) => ({
			...model,
			isDefault: model.id === modelId
		}))
	);
	appendLog(`[models] default model -> ${modelId}`);
};

export const performOtaAction = async (action: 'check' | 'download' | 'apply'): Promise<void> => {
	otaStatus.update((status) => ({
		...status,
		status:
			action === 'check'
				? 'Contacting release channel...'
				: action === 'download'
					? 'Downloading update bundle...'
					: 'Applying update bundle (simulated)'
	}));

	await new Promise((resolve) => setTimeout(resolve, 1000));

	otaStatus.update((status) => {
		if (action === 'check') {
			return {
				...status,
				lastCheckedAt: nowISO(),
				status: 'Update 1.7.0-rc2 is available'
			};
		}
		if (action === 'download') {
			return {
				...status,
				downloaded: true,
				status: 'Update downloaded and ready to apply'
			};
		}
		return {
			...status,
			currentVersion: status.availableVersion ?? status.currentVersion,
			availableVersion: null,
			downloaded: false,
			status: 'System reboot required to finish simulated OTA'
		};
	});

	appendLog(`[ota] ${action} action completed`);
};

export const saveApiKeys = (partial: Partial<ApiKeysState>): void => {
	apiKeys.update((prev) => ({
		openai: partial.openai ?? prev.openai,
		groq: partial.groq ?? prev.groq,
		axis: partial.axis ?? prev.axis,
		updatedAt: nowISO()
	}));
	appendLog('[keys] API keys saved (demo)');
};

export const refreshLogs = (): void => {
	appendLog('[logs] pulled latest admin log chunk');
};
