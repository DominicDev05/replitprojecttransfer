# Setting Up Telegram Channel for Signal Delivery

To receive trading signals from your CoinCatcher system, follow these steps to set up a Telegram channel:

## 1. Create a Telegram Channel

1. Open Telegram app
2. Click on the pencil icon (or "New Message" button)
3. Select "New Channel"
4. Enter a channel name (e.g., "CoinCatcher Signals")
5. Add a description
6. Choose "Public Channel" and select a unique username
7. Click "Create" to finish

## 2. Add Your Bot as Admin

1. Open your newly created channel
2. Click on the channel name at the top
3. Select "Administrators"
4. Click "Add Administrator"
5. Search for your bot by username (@CoinCatcherBot)
6. Select your bot
7. Enable all the necessary permissions:
   - Post Messages
   - Edit Messages
   - Delete Messages
8. Click "Save"

## 3. Update the Channel Name in the Script

1. Open `send_signal_to_channel.py`
2. Find the line: `CHANNEL = "@your_channel_username"`
3. Replace with your channel name: `CHANNEL = "@YourChannelName"`
4. Save the file

## 4. Test the Signal Delivery

Run the following command to test if signals can be delivered to your channel:

```
python send_signal_to_channel.py --channel @YourChannelName
```

If successful, you should see a sample MEME token signal in your channel.

## 5. Run the Full Pipeline

Once the test is successful, the main discovery pipeline will automatically send signals to your configured channel whenever new profitable tokens are discovered.

## Troubleshooting

- **Error: "Chat not found"** - Check that the channel name is correct and the bot is an admin
- **Error: "Not enough rights"** - Make sure your bot has admin rights with posting permissions
- **No messages showing up** - Check the logs for errors; ensure the bot was added as admin after the channel was created