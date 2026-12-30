'use strict';
// Compare the native UI and backend without recording usernames, account IDs
// or packet contents. A missing UI record alone cannot certify a clean entry.
const fs = require('node:fs');
const path = require('node:path');
const {createInterface} = require('node:readline');
const assert = require('node:assert/strict');

function summarizeLogin(steps, ui) {
    const requests = id => steps.filter(s => s.request === id).length;
    const namingRequests = requests(901) + requests(903);
    const characterListRequests = requests(17);
    const logins = requests(11);
    const completions = steps.filter(s => s.commandId === 904).length;
    const display = steps.find(s => s.commandId === 921);
    // tcp_message records dispatch before the socket writes either its
    // pre-response notifications, the response, or its post notifications.
    const profileBeforeLoginResponse = display?.response === 12 && display.event === 'tcp_notification';
    const observation = logins !== 1 ? 'check-login-count'
        : namingRequests ? 'nickname-request-observed'
        : ui.popup || ui.nameInput ? 'nickname-ui-observed'
        : characterListRequests && ui.characterSelect ? 'selection-without-recorded-naming'
        : 'incomplete';
    return {logins, namingRequests, completions, characterListRequests, profileBeforeLoginResponse, observation};
}

async function review(tag) {
    const root = path.resolve(__dirname, '../../runtime/runs');
    const valid = /^FirewallStartup-\d{8}-\d{6}$/;
    if (tag === 'latest') tag = fs.readdirSync(root).filter(n => valid.test(n)).sort().at(-1);
    function source(dir, name) {
        const file = path.join(root, dir, name);
        assert(fs.lstatSync(file).isFile() && fs.realpathSync.native(file) === file);
        return file;
    }
    let runId;
    if (/^InventoryRoundtrip-\d{8}-\d{9}$/.test(tag)) {
        runId = tag;
        const json = (dir, name) => JSON.parse(fs.readFileSync(source(dir, name), 'utf8').replace(/^\uFEFF/, ''));
        const {binding, firewallRun} = json(runId, 'controller-configuration.json');
        tag = path.basename(firewallRun);
        assert(valid.test(tag) && binding.runId === runId, 'Invalid run binding');
        const owner = json(tag, 'owned-client-process.json');
        assert(binding.clientPid === owner.ProcessId && Date.parse(binding.clientStartUtc) === Date.parse(owner.StartUtc),
            'Run and launch disagree');
    }
    assert(valid.test(tag), 'Use an InventoryRoundtrip or FirewallStartup directory name or latest');
    function lines(name) {
        return createInterface({input:fs.createReadStream(source(tag, name), {encoding:'utf8'}), crlfDelay:Infinity});
    }
    const steps = [], ui = {};
    let response;
    for await (const line of lines('backend-events.jsonl')) {
        if (!line.trim()) continue;
        const {time,event,requestCommand,responseCommand,responseResult,commandId} = JSON.parse(line);
        if (event === 'tcp_message') response = responseCommand;
        if (event === 'tcp_message' && [11,23,26,901,903,17,21].includes(requestCommand)) {
            steps.push({time,request:requestCommand,response:responseCommand,result:responseResult});
        } else if (['tcp_notification','tcp_post_response_notification'].includes(event) &&
            [921,904].includes(commandId)) {
            steps.push({time,event,commandId,response});
        }
    }
    for await (const line of lines('game.log')) {
        const time = line.match(/^\[([\d.:-]+)\]/)?.[1];
        if (!time) continue;
        if (line.includes('Applying input config for leaf-most node [WB_CreatePlayerIDPopup')) ui.popup ??= time;
        if (line.includes('Focused desired target AccountNicknameEdit')) ui.nameInput ??= time;
        if (line.includes('Applying input config for leaf-most node [WB_CharacterSelectMain')) ui.characterSelect ??= time;
    }
    return {tag, runId, steps, ui, ...summarizeLogin(steps, ui)};
}

module.exports = {review, summarizeLogin};
if (require.main === module) review(process.argv[2]).then(result => console.log(JSON.stringify(result,null,2)));
