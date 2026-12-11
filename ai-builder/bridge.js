const WebSocket = require('ws');
const fs = require('fs');
const path = require('path');

const wss = new WebSocket.Server({ port: 8080 });
console.log('AI Builder WebSocket bridge running on ws://localhost:8080');

wss.on('connection', function connection(ws) {
    console.log('Minecraft connected to AI Builder bridge.');
    const queueDir = path.join(__dirname, 'queue');
    fs.watch(queueDir, (eventType, filename) => {
        if (filename && filename.endsWith('.json')) {
            const filePath = path.join(queueDir, filename);
            setTimeout(() => {
                if (fs.existsSync(filePath)) {
                    const data = fs.readFileSync(filePath, 'utf8');
                    try {
                        const commands = JSON.parse(data);
                        commands.forEach(cmd => {
                            ws.send(JSON.stringify({
                                body: { commandLine: cmd },
                                header: { version: 1, messagePurpose: "commandRequest" }
                            }));
                        });
                        console.log(`Executed ${commands.length} AI build commands from ${filename}`);
                        fs.unlinkSync(filePath);
                    } catch (e) {
                        console.error('Error parsing command JSON:', e);
                    }
                }
            }, 500);
        }
    });
});
