'use strict';

// The installation owns one local profile. Its display name is distinct
// from the internal profile key, consent records and character names.
const DEFAULT_ACCOUNT_NAME = 'LocalLearner';

function initializeLocalProfile(app) {
    const {store, localAccount, commands} = app;
    if (!store.accountName(localAccount)) {
        // The existing transaction handles repeated initialization and name
        // collisions. Never take over another profile or rename a saved one.
        store.createAccountName(localAccount, DEFAULT_ACCOUNT_NAME);
    }

    function append(queue, suffix, payload) {
        const message = 'DC.Packet.SS2C_' + suffix;
        queue.push({commandId:commands['S2C_' + suffix], message,
            body:app.codec.encode(message, payload)});
    }

    // Only observe requests already handled by the local application. Keep the
    // original login, agreement decision, class list and character selection.
    return function completeAccountName(channel, commandId, output) {
        const context = app.contexts.get(channel);
        if (context?.state !== 'authenticated' || context.accountId !== localAccount) return;
        if (commandId === commands.C2S_ACCOUNT_LOGIN_REQ) {
            context.localName = null;
            const response = app.codec.decode(output.message, output.body);
            if (response.Result !== app.loginResults.SUCCESS &&
                response.Result !== app.loginResults.SUCCESS_FIRST) return;
            const nickname = store.accountName(localAccount);
            // A migrated installation with the default name already owned by
            // someone else retains the normal manual naming flow.
            if (!nickname) return;
            context.localName = {nickname, hardwareReceived:false, finished:false,
                agreed:response.eulaAgreementStatus === app.eulaStatuses.AGREEMENT};
            // CheckAccountNickname reads the community nickname synchronously
            // while processing a successful login. Publish the saved profile
            // first so that the native widget can take its existing-name path.
            append(output.notifications, 'FRIEND_INFO_NOT', {accountNickname:nickname});
            return;
        }

        const state = context.localName;
        if (!state) return;
        switch (commandId) {
        case commands.C2S_USER_HW_INFO_REQ:
            // The application normally publishes 921 here, too late for the
            // login widget. Do not send a duplicate on the hardware response.
            output.notifications = output.notifications.filter(n => n.commandId !== commands.S2C_FRIEND_INFO_NOT);
            state.hardwareReceived = true;
            return;
        case commands.C2S_ACCOUNT_AGREE_ANSWER_REQ:
            state.agreed = !!context.eulaHash && !!store.agreement(localAccount, context.eulaHash)?.is_agreed;
            return;
        case commands.C2S_ALIVE_REQ:
            break;
        case commands.C2S_FRIEND_CHECK_ACCOUNTNICKNAME_REQ:
        case commands.C2S_FRIEND_CREATE_ACCOUNTNICKNAME_REQ:
        case commands.C2S_ACCOUNT_CHARACTER_LIST_REQ:
        case commands.C2S_ACCOUNT_CHARACTER_CREATE_REQ:
        case commands.C2S_ACCOUNT_CHARACTER_DELETE_REQ:
        case commands.C2S_LOBBY_ENTER_REQ:
            state.finished = true;
            return;
        default:
            return;
        }
        // In prior runs the popup was created after the hardware response.
        // Only on a subsequent heartbeat, if the client has made no progress,
        // allow one completion for this same still-valid, consented profile.
        if (state.finished || !state.hardwareReceived || !state.agreed || !context.eulaHash) return;
        state.finished = true;
        if (context.selectedCharacter || store.accountName(localAccount) !== state.nickname ||
            !store.agreement(localAccount, context.eulaHash)?.is_agreed) return;
        // Heartbeats themselves do not require a session in Application.
        try {
            if (store.session(context.token) !== localAccount) return;
        } catch (error) {
            if (error.message === 'Invalid session') return;
            throw error;
        }
        append(output.postNotifications, 'FRIEND_CREATE_ACCOUNTNICKNAME_RES',
            {result:app.generic.SUCCESS, accountNickname:state.nickname});
    };
}

module.exports = {initializeLocalProfile};
