import discord
from discord.ext import commands
import json
import asyncio
import os
from datetime import datetime
from html import escape
import re

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# Configuration - HARDCODED FOR YOUR SERVER
STAFF_ROLE_ID = 1464612172591272009  # Your staff role ID

# Ticket categories with their details
TICKET_TYPES = [
    ("Account Issue", "Problems with your account", "🔐", ["Ingame Name", "Issue Details", "When did this issue start?"]),
    ("Password Change", "Request password change", "🔄", ["Ingame Name", "Reason for change", "Assets/Items for verification"]),
    ("Staff Application", "Apply to become staff", "👔", ["Ingame Name", "Age (IC)", "Phone Number (IC)", "IG Level", "Why do you want to be staff?"]),
    ("Bug Report", "Report a bug or glitch", "🐛", ["Ingame Name", "Bug Description", "Steps to reproduce", "Expected behavior"]),
    ("Other", "Any other issues", "❓", ["Ingame Name", "Issue Description"])
]

# Files for data storage
TICKETS_FILE = 'tickets.json'
FORUM_FILE = 'forum.json'

# Load/save data
def load_tickets():
    if os.path.exists(TICKETS_FILE):
        with open(TICKETS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_tickets(tickets):
    with open(TICKETS_FILE, 'w') as f:
        json.dump(tickets, f, indent=4)

def load_forum():
    if os.path.exists(FORUM_FILE):
        with open(FORUM_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_forum(forum):
    with open(FORUM_FILE, 'w') as f:
        json.dump(forum, f, indent=4)

tickets = load_tickets()
forum_data = load_forum()

@bot.event
async def on_ready():
    print(f'✅ {bot.user} is ready!')
    print(f'📊 Serving {len(bot.guilds)} servers')
    print(f'👥 Staff Role ID: {STAFF_ROLE_ID}')
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching,
        name="Aurora RPG Support's"
    ))

# Helper function to check if user is staff
def is_staff(member):
    return any(role.id == STAFF_ROLE_ID for role in member.roles)

# Setup command - SIMPLIFIED: NO AUTO CHANNEL CREATION
@bot.command()
@commands.has_permissions(administrator=True)
async def setup(ctx):
    """Setup the ticket and forum system"""
    embed = discord.Embed(
        title="🎫 System Setup Guide",
        description="**Manual Setup Required:**\n\nPlease create these channels manually:",
        color=0x5865F2
    )
    
    embed.add_field(
        name="🎫 **Ticket Category:**",
        value="1. Create a category named `Tickets`\n2. Tickets will be created inside this category",
        inline=False
    )
    
    embed.add_field(
        name="❓ **Forum Channels:**",
        value="**Optional:** Create these text channels:\n• `❓-questions` - For public questions\n• `💬-answers` - For question answers\n• `✅-solved` - For solved questions\n• `📚-guides` - For FAQs and guides",
        inline=False
    )
    
    embed.add_field(
        name="👑 **Staff Role:**",
        value=f"Staff Role ID: `{STAFF_ROLE_ID}`\nMake sure this role exists in your server",
        inline=False
    )
    
    embed.set_footer(text="After creating channels, use !panel to start")
    
    await ctx.send(embed=embed)

async def send_main_panel(ctx):
    """Send the main panel with ticket and forum options"""
    embed = discord.Embed(
        title="🎫 Ticket Creation",
        description="\n\nPress the button below to create a ticket!",
        color=0x5865F2
    )
    
    
    embed.set_footer(text="Use buttons below to get started")
    
    # Create buttons
    view = discord.ui.View(timeout=None)
    
    # Ticket button
    ticket_button = discord.ui.Button(
        label="Create Ticket",
        style=discord.ButtonStyle.primary,
        emoji="🎫",
        custom_id="create_ticket"
    )
    
    async def ticket_callback(interaction: discord.Interaction):
        # Create selection menu for ticket type
        options = [
            discord.SelectOption(
                label=type[0],
                description=type[1][:50],
                emoji=type[2],
                value=str(i)
            ) for i, type in enumerate(TICKET_TYPES)
        ]
        
        select = discord.ui.Select(
            placeholder="Select ticket type...",
            options=options,
            custom_id="ticket_type_select"
        )
        
        async def select_callback(select_interaction: discord.Interaction):
            if select_interaction.user != interaction.user:
                await select_interaction.response.send_message("This isn't your selection!", ephemeral=True)
                return
            
            type_index = int(select.values[0])
            ticket_type = TICKET_TYPES[type_index]
            
            # Start ticket creation
            await select_interaction.response.defer(ephemeral=True)
            await create_ticket_channel(select_interaction, ticket_type, type_index)
        
        select.callback = select_callback
        view2 = discord.ui.View()
        view2.add_item(select)
        
        await interaction.response.send_message(
            "Select the topic of your issue:",
            view=view2,
            ephemeral=True
        )
    
    ticket_button.callback = ticket_callback
    view.add_item(ticket_button)
    
    # Stats button
    stats_button = discord.ui.Button(
        label="Stats",
        style=discord.ButtonStyle.success,
        emoji="📊",
        custom_id="view_stats"
    )
    
    async def stats_callback(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await show_stats(interaction)
    
    stats_button.callback = stats_callback
    view.add_item(stats_button)
    
    await ctx.send(embed=embed, view=view)

class QuestionModal(discord.ui.Modal, title="Ask a Question"):
    """Modal for asking forum questions"""
    
    title_input = discord.ui.TextInput(
        label="Question Title",
        placeholder="What's your question? (Keep it clear and concise)",
        max_length=100,
        required=True
    )
    
    description = discord.ui.TextInput(
        label="Question Details",
        placeholder="Describe your question in detail...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )
    
    category = discord.ui.TextInput(
        label="Category (Optional)",
        placeholder="e.g., Gameplay, Technical, Rules, etc.",
        max_length=50,
        required=False
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        
        # Generate question ID
        question_id = len(forum_data.get("questions", [])) + 1
        
        # Store question
        if "questions" not in forum_data:
            forum_data["questions"] = []
        
        question = {
            "id": question_id,
            "author_id": interaction.user.id,
            "author_name": interaction.user.name,
            "title": self.title_input.value,
            "description": self.description.value,
            "category": self.category.value if self.category.value else "General",
            "created_at": datetime.now().isoformat(),
            "status": "open",
            "answers": [],
            "upvotes": [],
            "views": 0
        }
        
        forum_data["questions"].append(question)
        save_forum(forum_data)
        
        # Find questions channel
        guild = interaction.guild
        questions_channel = discord.utils.get(guild.text_channels, name="❓-questions")
        if not questions_channel:
            await interaction.followup.send(
                "❌ Questions channel not found!\nPlease create a channel named `❓-questions`",
                ephemeral=True
            )
            return
        
        # Create question embed
        embed = discord.Embed(
            title=f"❓ Question #{question_id}: {self.title_input.value}",
            description=self.description.value,
            color=0x5865F2
        )
        
        embed.add_field(name="Category", value=self.category.value if self.category.value else "General", inline=True)
        embed.add_field(name="Asked by", value=interaction.user.mention, inline=True)
        embed.add_field(name="Status", value="🟢 Open", inline=True)
        
        embed.set_footer(text=f"Question ID: {question_id} • Use !answer {question_id} to reply")
        embed.timestamp = datetime.now()
        
        # Create view for question
        view = QuestionView(question_id)
        
        # Send to questions channel
        message = await questions_channel.send(embed=embed, view=view)
        
        # Store message ID
        question["message_id"] = message.id
        question["channel_id"] = questions_channel.id
        save_forum(forum_data)
        
        # Send confirmation
        confirm_embed = discord.Embed(
            title="✅ Question Posted!",
            description=f"Your question has been posted in {questions_channel.mention}",
            color=0x00ff00
        )
        confirm_embed.add_field(name="Question ID", value=f"#{question_id}", inline=True)
        confirm_embed.add_field(name="Title", value=self.title_input.value, inline=True)
        
        await interaction.followup.send(embed=confirm_embed, ephemeral=True)

class QuestionView(discord.ui.View):
    """View for question interactions"""
    def __init__(self, question_id):
        super().__init__(timeout=None)
        self.question_id = question_id
    
    @discord.ui.button(label="Upvote", style=discord.ButtonStyle.success, emoji="👍", custom_id="upvote_question")
    async def upvote_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Find question
        question = None
        for q in forum_data.get("questions", []):
            if q["id"] == self.question_id:
                question = q
                break
        
        if not question:
            await interaction.response.send_message("Question not found!", ephemeral=True)
            return
        
        user_id = str(interaction.user.id)
        
        if user_id in question["upvotes"]:
            question["upvotes"].remove(user_id)
            action = "removed"
        else:
            question["upvotes"].append(user_id)
            action = "added"
        
        save_forum(forum_data)
        
        # Update button label
        button.label = f"Upvotes ({len(question['upvotes'])})"
        
        # Update message
        await self.update_question_message(interaction, question)
        
        await interaction.response.send_message(
            f"✅ {action.capitalize()} your upvote!",
            ephemeral=True
        )
    
    @discord.ui.button(label="Answer", style=discord.ButtonStyle.primary, emoji="💬", custom_id="answer_question")
    async def answer_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = AnswerModal(self.question_id)
        await interaction.response.send_modal(modal)
    
    @discord.ui.button(label="Solved", style=discord.ButtonStyle.secondary, emoji="✅", custom_id="mark_solved")
    async def solve_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Find question
        question = None
        for q in forum_data.get("questions", []):
            if q["id"] == self.question_id:
                question = q
                break
        
        if not question:
            await interaction.response.send_message("Question not found!", ephemeral=True)
            return
        
        # Check permissions (author or staff)
        if interaction.user.id != question["author_id"] and not is_staff(interaction.user):
            await interaction.response.send_message("Only the question author or staff can mark as solved!", ephemeral=True)
            return
        
        question["status"] = "solved"
        save_forum(forum_data)
        
        # Move to solved channel if exists
        guild = interaction.guild
        solved_channel = discord.utils.get(guild.text_channels, name="✅-solved")
        
        if solved_channel:
            try:
                # Get original message
                channel = guild.get_channel(question["channel_id"])
                if channel:
                    message = await channel.fetch_message(question["message_id"])
                    
                    # Update embed
                    embed = message.embeds[0] if message.embeds else None
                    if embed:
                        # Update status field
                        for i, field in enumerate(embed.fields):
                            if field.name == "Status":
                                embed.set_field_at(i, name="Status", value="✅ Solved", inline=True)
                                break
                        
                        # Send to solved channel
                        await solved_channel.send(embed=embed, view=None)
                        
                        # Delete from questions channel
                        await message.delete()
                        
                        # Update question data
                        question["channel_id"] = solved_channel.id
                        save_forum(forum_data)
            except:
                pass
        else:
            # Just update status if no solved channel
            try:
                channel = guild.get_channel(question["channel_id"])
                if channel:
                    message = await channel.fetch_message(question["message_id"])
                    embed = message.embeds[0] if message.embeds else None
                    if embed:
                        for i, field in enumerate(embed.fields):
                            if field.name == "Status":
                                embed.set_field_at(i, name="Status", value="✅ Solved", inline=True)
                                await message.edit(embed=embed, view=self)
                                break
            except:
                pass
        
        await interaction.response.send_message(
            "✅ Question marked as solved!",
            ephemeral=True
        )
    
    async def update_question_message(self, interaction, question):
        """Update the question message with current data"""
        try:
            channel = interaction.guild.get_channel(question["channel_id"])
            if channel:
                message = await channel.fetch_message(question["message_id"])
                embed = message.embeds[0] if message.embeds else None
                
                if embed:
                    # Update upvotes count in embed
                    for i, field in enumerate(embed.fields):
                        if field.name == "Upvotes":
                            embed.set_field_at(i, name="Upvotes", value=str(len(question["upvotes"])), inline=True)
                            return
                    
                    # Add upvotes field if not present
                    embed.add_field(name="Upvotes", value=str(len(question["upvotes"])), inline=True)
                    
                    await message.edit(embed=embed, view=self)
        except:
            pass

class AnswerModal(discord.ui.Modal, title="Post an Answer"):
    """Modal for answering questions"""
    
    def __init__(self, question_id):
        super().__init__()
        self.question_id = question_id
    
    answer = discord.ui.TextInput(
        label="Your Answer",
        placeholder="Provide a detailed answer to the question...",
        style=discord.TextStyle.paragraph,
        max_length=2000,
        required=True
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        
        # Find question
        question = None
        for q in forum_data.get("questions", []):
            if q["id"] == self.question_id:
                question = q
                break
        
        if not question:
            await interaction.followup.send("Question not found!", ephemeral=True)
            return
        
        # Add answer
        answer = {
            "author_id": interaction.user.id,
            "author_name": interaction.user.name,
            "answer": self.answer.value,
            "created_at": datetime.now().isoformat(),
            "is_staff": is_staff(interaction.user)
        }
        
        question["answers"].append(answer)
        save_forum(forum_data)
        
        # Find answers channel
        guild = interaction.guild
        answers_channel = discord.utils.get(guild.text_channels, name="💬-answers")
        
        # Send to answers channel if exists
        if answers_channel:
            # Create answer embed
            embed = discord.Embed(
                title=f"💬 Answer to Question #{self.question_id}: {question['title']}",
                description=self.answer.value,
                color=0x00ff00 if is_staff(interaction.user) else 0x5865F2
            )
            
            embed.add_field(name="Answered by", value=interaction.user.mention, inline=True)
            embed.add_field(name="Staff Answer", value="✅ Yes" if is_staff(interaction.user) else "❌ No", inline=True)
            embed.add_field(name="Original Question", value=question['title'][:50] + ("..." if len(question['title']) > 50 else ""), inline=True)
            
            embed.set_footer(text=f"Question ID: {self.question_id} • Asked by {question['author_name']}")
            embed.timestamp = datetime.now()
            
            await answers_channel.send(embed=embed)
        
        # Update question with answer count
        try:
            channel = guild.get_channel(question["channel_id"])
            if channel:
                message = await channel.fetch_message(question["message_id"])
                embed_msg = message.embeds[0] if message.embeds else None
                
                if embed_msg:
                    # Update or add answers field
                    for i, field in enumerate(embed_msg.fields):
                        if field.name == "Answers":
                            embed_msg.set_field_at(i, name="Answers", value=str(len(question["answers"])), inline=True)
                            await message.edit(embed=embed_msg)
                            break
                    else:
                        # Add answers field if not present
                        embed_msg.add_field(name="Answers", value=str(len(question["answers"])), inline=True)
                        await message.edit(embed=embed_msg)
        except:
            pass
        
        # Notify question author
        try:
            author = await guild.fetch_member(question["author_id"])
            if author:
                notify_embed = discord.Embed(
                    title="💬 New Answer to Your Question",
                    description=f"Your question **'{question['title']}'** has received a new answer!",
                    color=0x5865F2
                )
                notify_embed.add_field(name="Question ID", value=f"#{self.question_id}", inline=True)
                notify_embed.add_field(name="Answered by", value=interaction.user.mention, inline=True)
                notify_embed.add_field(name="Answer", value=self.answer.value[:500] + ("..." if len(self.answer.value) > 500 else ""), inline=False)
                
                await author.send(embed=notify_embed)
        except:
            pass
        
        await interaction.followup.send(
            f"✅ Answer posted to Question #{self.question_id}!",
            ephemeral=True
        )

async def create_ticket_channel(interaction, ticket_type, type_index):
    """Create a private ticket channel"""
    user = interaction.user
    guild = interaction.guild
    
    # Get ticket category
    category = discord.utils.get(guild.categories, name="Tickets")
    if not category:
        await interaction.followup.send(
            "❌ Tickets category not found!\nPlease create a category named `Tickets` first.",
            ephemeral=True
        )
        return
    
    # Generate ticket number
    ticket_num = len(tickets) + 1
    
    # Create channel
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_messages=True)
    }
    
    # Add staff role
    staff_role = guild.get_role(STAFF_ROLE_ID)
    if staff_role:
        overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
    else:
        await interaction.followup.send(
            f"⚠️ Staff role (ID: {STAFF_ROLE_ID}) not found! Tickets will be created without staff access.",
            ephemeral=True
        )
    
    channel_name = f"ticket-{ticket_num}-{user.name[:20]}"
    channel_name = re.sub(r'[^a-z0-9-]', '', channel_name.lower())
    
    channel = await category.create_text_channel(
        name=channel_name,
        overwrites=overwrites,
        topic=f"{ticket_type[0]} - {user.name} (ID: {user.id})"
    )
    
    # Save ticket info
    tickets[str(channel.id)] = {
        "user_id": user.id,
        "ticket_num": ticket_num,
        "ticket_type": ticket_type[0],
        "type_index": type_index,
        "created_at": datetime.now().isoformat(),
        "status": "open",
        "claimed_by": None,
        "messages": [],
        "form_answers": [],
        "form_completed": False
    }
    save_tickets(tickets)
    
    # Send welcome embed with form
    embed = discord.Embed(
        title=f"{ticket_type[2]} Ticket #{ticket_num} - {ticket_type[0]}",
        description=f"Welcome {user.mention}! Please provide the following information:\n\n**Please answer each question in a separate message:**",
        color=0x5865F2
    )
    
    for i, question in enumerate(ticket_type[3], 1):
        embed.add_field(name=f"Question {i}:", value=question, inline=False)
    
    embed.add_field(
        name="📝 Instructions:",
        value="Reply to this message with your answers **one by one**, in order.\nType `cancel` at any time to cancel.",
        inline=False
    )
    
    embed.set_footer(text=f"Ticket #{ticket_num} • Aurora RPG Support")
    embed.timestamp = datetime.now()
    
    # Create control buttons
    view = TicketControlView(channel.id, user.id, ticket_num)
    
    # Send to channel
    form_msg = await channel.send(f"{user.mention} {staff_role.mention if staff_role else ''}", embed=embed, view=view)
    
    # Store form message ID for tracking
    tickets[str(channel.id)]["form_message_id"] = form_msg.id
    tickets[str(channel.id)]["form_step"] = 0
    tickets[str(channel.id)]["form_questions"] = ticket_type[3]
    save_tickets(tickets)
    
    await interaction.followup.send(
        f"✅ Ticket created! Go to {channel.mention}",
        ephemeral=True
    )

class TicketControlView(discord.ui.View):
    """View for ticket control buttons"""
    def __init__(self, channel_id, user_id, ticket_num):
        super().__init__(timeout=None)
        self.channel_id = channel_id
        self.user_id = user_id
        self.ticket_num = ticket_num
    
    @discord.ui.button(label="Claim", style=discord.ButtonStyle.success, emoji="✅", custom_id="claim_ticket")
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Only staff can claim tickets!", ephemeral=True)
            return
        
        ticket = tickets.get(str(self.channel_id))
        if not ticket:
            await interaction.response.send_message("Ticket not found!", ephemeral=True)
            return
        
        if ticket["claimed_by"]:
            claimant = await bot.fetch_user(ticket["claimed_by"])
            await interaction.response.send_message(
                f"This ticket is already claimed by {claimant.mention}!", 
                ephemeral=True
            )
            return
        
        # Update ticket
        ticket["claimed_by"] = interaction.user.id
        ticket["claimed_at"] = datetime.now().isoformat()
        save_tickets(tickets)
        
        # Update button
        button.label = f"Claimed by {interaction.user.name[:15]}"
        button.style = discord.ButtonStyle.secondary
        button.disabled = True
        
        # Add unclaim button
        unclaim_button = discord.ui.Button(
            label="Unclaim",
            style=discord.ButtonStyle.danger,
            emoji="❌",
            custom_id="unclaim_ticket"
        )
        
        async def unclaim_callback(unclaim_interaction: discord.Interaction):
            if not is_staff(unclaim_interaction.user):
                await unclaim_interaction.response.send_message("Staff only!", ephemeral=True)
                return
            
            if ticket["claimed_by"] != unclaim_interaction.user.id:
                await unclaim_interaction.response.send_message(
                    "You didn't claim this ticket!", 
                    ephemeral=True
                )
                return
            
            # Unclaim ticket
            ticket["claimed_by"] = None
            ticket.pop("claimed_at", None)
            save_tickets(tickets)
            
            # Reset claim button
            button.label = "Claim"
            button.style = discord.ButtonStyle.success
            button.disabled = False
            
            # Remove unclaim button
            self.remove_item(unclaim_button)
            
            await unclaim_interaction.response.edit_message(view=self)
            
            # Send notification
            embed = discord.Embed(
                title="📝 Ticket Unclaimed",
                description=f"{unclaim_interaction.user.mention} unclaimed this ticket",
                color=0xff9900
            )
            await interaction.channel.send(embed=embed)
        
        unclaim_button.callback = unclaim_callback
        self.add_item(unclaim_button)
        
        await interaction.response.edit_message(view=self)
        
        # Send claim notification
        embed = discord.Embed(
            title="✅ Ticket Claimed",
            description=f"{interaction.user.mention} has claimed this ticket",
            color=0x00ff00
        )
        await interaction.channel.send(embed=embed)
    
    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="close_ticket")
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        ticket = tickets.get(str(self.channel_id))
        if not ticket:
            await interaction.response.send_message("Ticket not found!", ephemeral=True)
            return
        
        user = interaction.guild.get_member(self.user_id)
        if not user:
            try:
                user = await interaction.guild.fetch_member(self.user_id)
            except:
                user = None
        
        # Check permissions
        if not is_staff(interaction.user) and interaction.user.id != self.user_id:
            await interaction.response.send_message("You can't close this ticket!", ephemeral=True)
            return
        
        # Create confirmation
        confirm_embed = discord.Embed(
            title="🔒 Close Ticket",
            description="Are you sure you want to close this ticket?\n\n**Transcript will be saved and sent to DMs.**",
            color=0xff0000
        )
        
        confirm_view = discord.ui.View()
        
        yes_button = discord.ui.Button(label="Yes, Close", style=discord.ButtonStyle.danger, emoji="✅")
        no_button = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary, emoji="❌")
        
        async def yes_callback(confirm_interaction: discord.Interaction):
            if confirm_interaction.user != interaction.user:
                await confirm_interaction.response.send_message("Not your confirmation!", ephemeral=True)
                return
            
            await confirm_interaction.response.defer()
            
            try:
                # Generate transcript
                transcript_file = await generate_transcript(interaction.channel, ticket, user)
                
                # Update ticket status
                ticket["status"] = "closed"
                ticket["closed_by"] = interaction.user.id
                ticket["closed_at"] = datetime.now().isoformat()
                save_tickets(tickets)
                
                # Send closing message
                close_embed = discord.Embed(
                    title="🔒 Ticket Closed",
                    description=f"Closed by {interaction.user.mention}\n\n**Transcript has been saved.**",
                    color=0xff0000
                )
                close_embed.set_footer(text="Channel will be deleted in 10 seconds")
                
                await interaction.channel.send(embed=close_embed)
                
                # Send transcript to staff
                if is_staff(interaction.user):
                    try:
                        with open(transcript_file, "rb") as f:
                            await interaction.user.send(
                                f"📄 Transcript for Ticket #{self.ticket_num}",
                                file=discord.File(f, f"ticket_{self.ticket_num}_transcript.html")
                            )
                    except:
                        pass  # User might have DMs disabled
                
                # Send transcript to ticket creator
                if user and user.id != interaction.user.id:
                    try:
                        with open(transcript_file, "rb") as f:
                            await user.send(
                                f"📄 Transcript for your Ticket #{self.ticket_num}",
                                file=discord.File(f, f"ticket_{self.ticket_num}_transcript.html")
                            )
                    except:
                        pass  # User might have DMs disabled
                
                # Clean up file
                if os.path.exists(transcript_file):
                    os.remove(transcript_file)
                
            except Exception as e:
                print(f"Error generating transcript: {e}")
                error_embed = discord.Embed(
                    title="⚠️ Transcript Error",
                    description="Could not generate transcript. Ticket will still be closed.",
                    color=0xff9900
                )
                await interaction.channel.send(embed=error_embed)
            
            # Delete channel after delay
            await asyncio.sleep(10)
            await interaction.channel.delete()
        
        async def no_callback(confirm_interaction: discord.Interaction):
            if confirm_interaction.user != interaction.user:
                await confirm_interaction.response.send_message("Not your confirmation!", ephemeral=True)
                return
            
            await confirm_interaction.response.edit_message(
                content="Ticket closure cancelled.",
                embed=None,
                view=None
            )
        
        yes_button.callback = yes_callback
        no_button.callback = no_callback
        confirm_view.add_item(yes_button)
        confirm_view.add_item(no_button)
        
        await interaction.response.send_message(
            embed=confirm_embed,
            view=confirm_view,
            ephemeral=True
        )
    
    @discord.ui.button(label="Transcript", style=discord.ButtonStyle.secondary, emoji="📄", custom_id="get_transcript")
    async def transcript_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Staff only!", ephemeral=True)
            return
        
        await interaction.response.defer(ephemeral=True)
        
        ticket = tickets.get(str(self.channel_id))
        if not ticket:
            await interaction.followup.send("Ticket not found!", ephemeral=True)
            return
        
        user = interaction.guild.get_member(self.user_id)
        
        try:
            transcript_file = await generate_transcript(
                interaction.channel, 
                ticket, 
                user
            )
            
            with open(transcript_file, "rb") as f:
                await interaction.user.send(
                    f"📄 Transcript for Ticket #{self.ticket_num}",
                    file=discord.File(f, f"ticket_{self.ticket_num}_transcript.html")
                )
            await interaction.followup.send("✅ Transcript sent to your DMs!", ephemeral=True)
        except Exception as e:
            print(f"Error: {e}")
            await interaction.followup.send("❌ Could not generate transcript!", ephemeral=True)
        finally:
            # Clean up file
            if os.path.exists(transcript_file):
                os.remove(transcript_file)

async def generate_transcript(channel, ticket, user: discord.Member | None):
    """Generate HTML transcript for ticket"""
    ticket_num = ticket["ticket_num"]
    ticket_type = ticket["ticket_type"]
    created_at = datetime.fromisoformat(ticket["created_at"])
    
    # Get ticket type details
    ticket_type_obj = next((t for t in TICKET_TYPES if t[0] == ticket_type), None)
    
    # Collect messages
    messages = []
    try:
        async for msg in channel.history(limit=None, oldest_first=True):
            messages.append({
                "author": msg.author.name,
                "author_id": msg.author.id,
                "content": msg.content,
                "timestamp": msg.created_at,
                "attachments": [att.url for att in msg.attachments],
                "is_staff": is_staff(msg.author) if isinstance(msg.author, discord.Member) else False,
                "is_bot": msg.author.bot
            })
    except:
        # Use stored messages if history fails
        messages = ticket.get("messages", [])
    
    # Create HTML transcript
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ticket #{ticket_num} - {ticket_type}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #36393f;
            color: #dcddde;
            line-height: 1.6;
            padding: 20px;
        }}
        .container {{
            max-width: 900px;
            margin: 0 auto;
            background: #2f3136;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }}
        .header {{
            background: #202225;
            padding: 25px;
            border-bottom: 1px solid #42454a;
        }}
        .header h1 {{
            color: white;
            font-size: 24px;
            margin-bottom: 10px;
        }}
        .ticket-info {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }}
        .info-box {{
            background: #40444b;
            padding: 12px;
            border-radius: 5px;
        }}
        .info-label {{
            color: #b9bbbe;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 5px;
        }}
        .info-value {{
            color: white;
            font-size: 14px;
        }}
        .form-section {{
            background: #40444b;
            margin: 20px;
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #5865f2;
        }}
        .form-title {{
            color: white;
            font-size: 18px;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .form-item {{
            margin-bottom: 15px;
            padding: 12px;
            background: #36393f;
            border-radius: 5px;
        }}
        .form-question {{
            color: #b9bbbe;
            font-weight: 600;
            margin-bottom: 5px;
            font-size: 14px;
        }}
        .form-answer {{
            color: #dcddde;
            white-space: pre-wrap;
            font-size: 14px;
        }}
        .messages {{
            padding: 20px;
        }}
        .message {{
            margin-bottom: 20px;
            padding: 15px;
            background: #36393f;
            border-radius: 8px;
            border-left: 4px solid #5865f2;
        }}
        .message-header {{
            display: flex;
            align-items: center;
            margin-bottom: 10px;
        }}
        .avatar {{
            width: 40px;
            height: 40px;
            background: #7289da;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-right: 12px;
            font-weight: bold;
            color: white;
            font-size: 18px;
        }}
        .author-info {{
            flex: 1;
        }}
        .author-name {{
            font-weight: bold;
            color: white;
            font-size: 16px;
        }}
        .badge {{
            display: inline-block;
            font-size: 11px;
            padding: 2px 8px;
            border-radius: 3px;
            margin-left: 8px;
        }}
        .staff-badge {{
            background: #5865f2;
            color: white;
        }}
        .bot-badge {{
            background: #43b581;
            color: white;
        }}
        .timestamp {{
            color: #72767d;
            font-size: 12px;
            margin-top: 2px;
        }}
        .message-content {{
            color: #dcddde;
            white-space: pre-wrap;
            word-wrap: break-word;
            font-size: 14px;
            line-height: 1.5;
        }}
        .attachments {{
            margin-top: 10px;
            padding-top: 10px;
            border-top: 1px solid #40444b;
        }}
        .attachment {{
            color: #00aff4;
            text-decoration: none;
            font-size: 14px;
            display: inline-block;
            margin-right: 10px;
        }}
        .attachment:hover {{
            text-decoration: underline;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #72767d;
            font-size: 12px;
            border-top: 1px solid #42454a;
            background: #202225;
        }}
        .footer a {{
            color: #5865f2;
            text-decoration: none;
        }}
        .empty-message {{
            color: #72767d;
            font-style: italic;
            padding: 20px;
            text-align: center;
        }}
        @media (max-width: 768px) {{
            .container {{
                border-radius: 0;
            }}
            .ticket-info {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🎫 Ticket #{ticket_num} - {escape(ticket_type)}</h1>
            <div class="ticket-info">
                <div class="info-box">
                    <div class="info-label">User</div>
                      <div class="info-value">{escape(user.display_name if user else "Unknown User")}</div>
                </div>
                <div class="info-box">
                    <div class="info-label">Ticket Type</div>
                    <div class="info-value">{escape(ticket_type)}</div>
                </div>
                <div class="info-box">
                    <div class="info-label">Created</div>
                    <div class="info-value">{created_at.strftime('%Y-%m-%d %H:%M:%S')}</div>
                </div>
                <div class="info-box">
                    <div class="info-label">Status</div>
                    <div class="info-value">{ticket.get('status', 'open').title()}</div>
                </div>
            </div>
        </div>"""
    
    # Add form answers section
    if ticket.get("form_answers") and ticket_type_obj:
        html += """
        <div class="form-section">
            <div class="form-title">📋 Form Answers</div>"""
        
        questions = ticket_type_obj[3]
        answers = ticket["form_answers"]
        
        for i, (question, answer) in enumerate(zip(questions, answers)):
            html += f"""
            <div class="form-item">
                <div class="form-question">{i+1}. {escape(question)}</div>
                <div class="form-answer">{escape(answer) if answer else "Not provided"}</div>
            </div>"""
        
        html += """
        </div>"""
    
    # Add messages section
    html += """
        <div class="messages">
            <div style="color: white; font-size: 18px; margin-bottom: 15px; display: flex; align-items: center; gap: 10px;">
                💬 Conversation
            </div>"""
    
    if messages:
        for msg in messages:
            author_initial = msg["author"][0].upper() if msg["author"] else "?"
            timestamp = msg["timestamp"].strftime('%Y-%m-%d %H:%M:%S') if hasattr(msg["timestamp"], 'strftime') else datetime.fromisoformat(msg["timestamp"]).strftime('%Y-%m-%d %H:%M:%S')
            
            html += f"""
            <div class="message">
                <div class="message-header">
                    <div class="avatar">{author_initial}</div>
                    <div class="author-info">
                        <div class="author-name">
                            {escape(msg["author"])}
                            {"<span class='badge staff-badge'>STAFF</span>" if msg.get("is_staff") else ""}
                            {"<span class='badge bot-badge'>BOT</span>" if msg.get("is_bot") else ""}
                        </div>
                        <div class="timestamp">{timestamp}</div>
                    </div>
                </div>
                <div class="message-content">{escape(msg["content"]) if msg["content"] else "<span class='empty-message'>[No content]</span>"}</div>"""
            
            if msg.get("attachments"):
                html += '<div class="attachments">'
                for att in msg["attachments"]:
                    html += f'<a href="{att}" class="attachment" target="_blank">📎 Attachment</a>'
                html += '</div>'
            
            html += """
            </div>"""
    else:
        html += """
            <div class="empty-message">
                No messages found in this ticket.
            </div>"""
    
    html += f"""
        </div>
        
        <div class="footer">
            <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p style="margin-top: 8px; color: #5865f2; font-size: 11px;">
                Made by Muaz Raheel • For 
            </p>
        </div>
    </div>
</body>
</html>"""
    
    # Save to file
    filename = f"transcript_{ticket_num}.html"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(html)
    
    return filename

# Ticket form handler
@bot.event
async def on_message(message):
    # Ignore bot messages
    if message.author.bot:
        await bot.process_commands(message)
        return
    
    # Check if message is in a ticket channel
    if isinstance(message.channel, discord.TextChannel) and message.channel.name.startswith("ticket-"):
        channel_id = str(message.channel.id)
        
        if channel_id in tickets:
            ticket = tickets[channel_id]
            
            # Check if user is filling out form
            if "form_step" in ticket and message.author.id == ticket["user_id"] and not ticket.get("form_completed", False):
                # Check for cancellation
                if message.content.lower() == "cancel":
                    cancel_embed = discord.Embed(
                        title="❌ Ticket Cancelled",
                        description=f"{message.author.mention} cancelled the ticket.",
                        color=0xff0000
                    )
                    await message.channel.send(embed=cancel_embed)
                    
                    # Delete channel after delay
                    await asyncio.sleep(5)
                    await message.channel.delete()
                    del tickets[channel_id]
                    save_tickets(tickets)
                    return
                
                # Store answer
                current_step = ticket["form_step"]
                questions = ticket["form_questions"]
                
                if current_step < len(questions):
                    if "form_answers" not in ticket:
                        ticket["form_answers"] = []
                    
                    ticket["form_answers"].append(message.content)
                    ticket["form_step"] = current_step + 1
                    
                    # Delete user's message (optional)
                    try:
                        await message.delete()
                    except:
                        pass
                    
                    # Check if all questions answered
                    if current_step + 1 >= len(questions):
                        # All questions answered, show summary
                        embed = discord.Embed(
                            title=f"✅ Form Completed - {ticket['ticket_type']}",
                            description=f"Thank you {message.author.mention}! Here's what you provided:",
                            color=0x00ff00
                        )
                        
                        for i, (question, answer) in enumerate(zip(questions, ticket["form_answers"]), 1):
                            embed.add_field(name=f"{i}. {question}", value=answer[:1024], inline=False)
                        
                        embed.add_field(
                            name="👑 Staff Notified",
                            value="Support team has been notified and will assist you shortly.",
                            inline=False
                        )
                        
                        embed.set_footer(text=f"Ticket #{ticket['ticket_num']} • Ready for support")
                        
                        await message.channel.send(embed=embed)
                        
                        # Mark form as completed
                        ticket["form_completed"] = True
                        
                        # Notify staff
                        staff_role = message.guild.get_role(STAFF_ROLE_ID)
                        if staff_role:
                            await message.channel.send(f"{staff_role.mention} New ticket submission ready for review!")
                    
                    else:
                        # Ask next question
                        next_question = questions[current_step + 1]
                        embed = discord.Embed(
                            title=f"Question {current_step + 2}/{len(questions)}",
                            description=f"**{next_question}**\n\nType `cancel` to cancel.",
                            color=0x5865F2
                        )
                        await message.channel.send(embed=embed)
                    
                    save_tickets(tickets)
            
            # Track messages for transcript
            if "messages" not in ticket:
                ticket["messages"] = []
            
            ticket["messages"].append({
                "author": message.author.name,
                "author_id": message.author.id,
                "content": message.content,
                "timestamp": message.created_at.isoformat(),
                "attachments": [att.url for att in message.attachments],
                "is_staff": is_staff(message.author) if isinstance(message.author, discord.Member) else False,
                "is_bot": message.author.bot
            })
            
            # Keep only last 200 messages
            if len(ticket["messages"]) > 200:
                ticket["messages"] = ticket["messages"][-200:]
            
            save_tickets(tickets)
    
    await bot.process_commands(message)

# Forum Commands
@bot.command()
async def ask(ctx, *, question=None):
    """Ask a question in the forum"""
    if not question:
        embed = discord.Embed(
            title="❓ Ask a Question",
            description="Use this command to ask a question in the forum.\n\n**Usage:** `!ask Your question here?`\n**Example:** `!ask How do I reset my password?`",
            color=0x5865F2
        )
        await ctx.send(embed=embed)
        return
    
    # Check if questions channel exists
    questions_channel = discord.utils.get(ctx.guild.text_channels, name="❓-questions")
    if not questions_channel:
        embed = discord.Embed(
            title="❌ Channel Not Found",
            description="Please create a channel named `❓-questions` for forum questions.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    # Generate question ID
    question_id = len(forum_data.get("questions", [])) + 1
    
    # Store question
    if "questions" not in forum_data:
        forum_data["questions"] = []
    
    question_data = {
        "id": question_id,
        "author_id": ctx.author.id,
        "author_name": ctx.author.name,
        "title": question[:100],
        "description": question,
        "category": "General",
        "created_at": datetime.now().isoformat(),
        "status": "open",
        "answers": [],
        "upvotes": [],
        "views": 0
    }
    
    forum_data["questions"].append(question_data)
    save_forum(forum_data)
    
    # Create question embed
    embed = discord.Embed(
        title=f"❓ Question #{question_id}: {question[:100]}" + ("..." if len(question) > 100 else ""),
        description=question,
        color=0x5865F2
    )
    
    embed.add_field(name="Category", value="General", inline=True)
    embed.add_field(name="Asked by", value=ctx.author.mention, inline=True)
    embed.add_field(name="Status", value="🟢 Open", inline=True)
    
    embed.set_footer(text=f"Question ID: {question_id} • Use !answer {question_id} to reply")
    embed.timestamp = datetime.now()
    
    # Create view for question
    view = QuestionView(question_id)
    
    # Send to questions channel
    message = await questions_channel.send(embed=embed, view=view)
    
    # Store message ID
    question_data["message_id"] = message.id
    question_data["channel_id"] = questions_channel.id
    save_forum(forum_data)
    
    # Send confirmation
    confirm_embed = discord.Embed(
        title="✅ Question Posted!",
        description=f"Your question has been posted in {questions_channel.mention}",
        color=0x00ff00
    )
    confirm_embed.add_field(name="Question ID", value=f"#{question_id}", inline=True)
    confirm_embed.add_field(name="Title", value=question[:100], inline=True)
    
    await ctx.send(embed=confirm_embed)

@bot.command()
async def answer(ctx, question_id: int = None, *, answer=None):
    """Answer a forum question"""
    if not question_id or not answer:
        embed = discord.Embed(
            title="💬 Answer a Question",
            description="Use this command to answer a forum question.\n\n**Usage:** `!answer [ID] Your answer here`\n**Example:** `!answer 1 Go to settings and click reset password`",
            color=0x5865F2
        )
        await ctx.send(embed=embed)
        return
    
    # Find question
    question = None
    for q in forum_data.get("questions", []):
        if q["id"] == question_id:
            question = q
            break
    
    if not question:
        await ctx.send(f"❌ Question #{question_id} not found!")
        return
    
    # Add answer
    answer_data = {
        "author_id": ctx.author.id,
        "author_name": ctx.author.name,
        "answer": answer,
        "created_at": datetime.now().isoformat(),
        "is_staff": is_staff(ctx.author)
    }
    
    question["answers"].append(answer_data)
    save_forum(forum_data)
    
    # Find answers channel
    answers_channel = discord.utils.get(ctx.guild.text_channels, name="💬-answers")
    
    # Send to answers channel if exists
    if answers_channel:
        # Create answer embed
        embed = discord.Embed(
            title=f"💬 Answer to Question #{question_id}: {question['title']}",
            description=answer,
            color=0x00ff00 if is_staff(ctx.author) else 0x5865F2
        )
        
        embed.add_field(name="Answered by", value=ctx.author.mention, inline=True)
        embed.add_field(name="Staff Answer", value="✅ Yes" if is_staff(ctx.author) else "❌ No", inline=True)
        embed.add_field(name="Original Question", value=question['title'][:50] + ("..." if len(question['title']) > 50 else ""), inline=True)
        
        embed.set_footer(text=f"Question ID: {question_id} • Asked by {question['author_name']}")
        embed.timestamp = datetime.now()
        
        await answers_channel.send(embed=embed)
    
    # Update question with answer count
    try:
        channel = ctx.guild.get_channel(question["channel_id"])
        if channel:
            message = await channel.fetch_message(question["message_id"])
            embed_msg = message.embeds[0] if message.embeds else None
            
            if embed_msg:
                # Update or add answers field
                for i, field in enumerate(embed_msg.fields):
                    if field.name == "Answers":
                        embed_msg.set_field_at(i, name="Answers", value=str(len(question["answers"])), inline=True)
                        await message.edit(embed=embed_msg)
                        break
                else:
                    # Add answers field if not present
                    embed_msg.add_field(name="Answers", value=str(len(question["answers"])), inline=True)
                    await message.edit(embed=embed_msg)
    except:
        pass
    
    # Notify question author
    try:
        author = await ctx.guild.fetch_member(question["author_id"])
        if author:
            notify_embed = discord.Embed(
                title="💬 New Answer to Your Question",
                description=f"Your question **'{question['title']}'** has received a new answer!",
                color=0x5865F2
            )
            notify_embed.add_field(name="Question ID", value=f"#{question_id}", inline=True)
            notify_embed.add_field(name="Answered by", value=ctx.author.mention, inline=True)
            notify_embed.add_field(name="Answer", value=answer[:500] + ("..." if len(answer) > 500 else ""), inline=False)
            
            await author.send(embed=notify_embed)
    except:
        pass
    
    await ctx.send(f"✅ Answer posted to Question #{question_id}!")

@bot.command()
async def solve(ctx, question_id: int = None):
    """Mark a question as solved"""
    if not question_id:
        embed = discord.Embed(
            title="✅ Mark as Solved",
            description="Mark a question as solved.\n\n**Usage:** `!solve [ID]`\n**Example:** `!solve 1`",
            color=0x5865F2
        )
        await ctx.send(embed=embed)
        return
    # ip command
@bot.command()
async def ip(ctx):
    embed = discord.Embed(
        title="🌐 Server IP",
        color=0x00b0f4
    )

    embed.add_field(
        name="🎮 Server Name",
        value="[ENG] Aurora RPG (PC/MOBILE)",
        inline=False
    )

    embed.add_field(
        name="📡 Server IP",
        value="`146.59.83.254:8888`",
        inline=False
    )

    embed.set_footer(text="Aurora RPG • See you in-game!")

    await ctx.send(embed=embed)

    # Find question
    question = None
    for q in forum_data.get("questions", []):
        if q["id"] == question_id:
            question = q
            break
    
    if not question:
        await ctx.send(f"❌ Question #{question_id} not found!")
        return
    
    # Check permissions (author or staff)
    if ctx.author.id != question["author_id"] and not is_staff(ctx.author):
        await ctx.send("❌ Only the question author or staff can mark as solved!")
        return
    
    question["status"] = "solved"
    save_forum(forum_data)
    
    # Move to solved channel if exists
    solved_channel = discord.utils.get(ctx.guild.text_channels, name="✅-solved")
    
    if solved_channel:
        try:
            # Get original message
            channel = ctx.guild.get_channel(question["channel_id"])
            if channel:
                message = await channel.fetch_message(question["message_id"])
                
                # Update embed
                embed = message.embeds[0] if message.embeds else None
                if embed:
                    # Update status field
                    for i, field in enumerate(embed.fields):
                        if field.name == "Status":
                            embed.set_field_at(i, name="Status", value="✅ Solved", inline=True)
                            break
                    
                    # Send to solved channel
                    await solved_channel.send(embed=embed, view=None)
                    
                    # Delete from questions channel
                    await message.delete()
                    
                    # Update question data
                    question["channel_id"] = solved_channel.id
                    save_forum(forum_data)
        except:
            pass
    else:
        # Just update status
        try:
            channel = ctx.guild.get_channel(question["channel_id"])
            if channel:
                message = await channel.fetch_message(question["message_id"])
                embed = message.embeds[0] if message.embeds else None
                if embed:
                    for i, field in enumerate(embed.fields):
                        if field.name == "Status":
                            embed.set_field_at(i, name="Status", value="✅ Solved", inline=True)
                            await message.edit(embed=embed)
                            break
        except:
            pass
    
    await ctx.send(f"✅ Question #{question_id} marked as solved!")

@bot.command()
async def faq(ctx, *, content=None):
    """Add an FAQ entry"""
    if not content:
        embed = discord.Embed(
            title="📚 Add FAQ",
            description="Add an FAQ entry to the guides channel.\n\n**Usage:** `!faq Your FAQ content`\n**Example:** `!faq How to reset password: Go to settings > Security > Reset Password`",
            color=0x5865F2
        )
        await ctx.send(embed=embed)
        return
    
    # Find or create guides channel
    guides_channel = discord.utils.get(ctx.guild.text_channels, name="📚-guides")
    if not guides_channel:
        embed = discord.Embed(
            title="❌ Channel Not Found",
            description="Please create a channel named `📚-guides` for FAQs.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    # Create FAQ embed
    embed = discord.Embed(
        title="📚 FAQ Entry",
        description=content,
        color=0x00ff00
    )
    
    embed.add_field(name="Added by", value=ctx.author.mention, inline=True)
    embed.add_field(name="Type", value="FAQ", inline=True)
    
    embed.set_footer(text=f"Added by {ctx.author.name}")
    embed.timestamp = datetime.now()
    
    await guides_channel.send(embed=embed)
    await ctx.send("✅ FAQ added to guides channel!")

async def show_active_questions(interaction):
    """Show active forum questions"""
    active_questions = [q for q in forum_data.get("questions", []) if q.get("status") == "open"]
    
    if not active_questions:
        embed = discord.Embed(
            title="📋 Active Questions",
            description="No active questions at the moment.",
            color=0x00ff00
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return
    
    embed = discord.Embed(
        title="📋 Active Questions",
        color=0x5865F2
    )
    
    for question in active_questions[:5]:  # Show first 5
        answers_count = len(question.get("answers", []))
        upvotes_count = len(question.get("upvotes", []))
        
        embed.add_field(
            name=f"#{question['id']}: {question['title']}",
            value=f"By: {question['author_name']}\nAnswers: {answers_count} • Upvotes: {upvotes_count}\nCategory: {question.get('category', 'General')}",
            inline=False
        )
    
    if len(active_questions) > 5:
        embed.set_footer(text=f"And {len(active_questions) - 5} more questions...")
    
    await interaction.followup.send(embed=embed, ephemeral=True)

async def show_stats(interaction):
    """Show statistics"""
    open_tickets = sum(1 for ticket in tickets.values() if ticket.get("status") == "open")
    total_tickets = len(tickets)
    
    active_questions = [q for q in forum_data.get("questions", []) if q.get("status") == "open"]
    total_questions = len(forum_data.get("questions", []))
    
# Ticket commands
@bot.command()
async def claim(ctx):
    """Claim current ticket (staff only)"""
    if not ctx.channel.name.startswith("ticket-"):
        embed = discord.Embed(
            title="❌ Error",
            description="This is not a ticket channel!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not is_staff(ctx.author):
        embed = discord.Embed(
            title="❌ Permission Denied",
            description="Only staff can claim tickets!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    channel_id = str(ctx.channel.id)
    ticket = tickets.get(channel_id)
    
    if not ticket:
        embed = discord.Embed(
            title="❌ Error",
            description="Ticket not found!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if ticket.get("claimed_by"):
        claimant = await bot.fetch_user(ticket["claimed_by"])
        embed = discord.Embed(
            title="❌ Already Claimed",
            description=f"This ticket is already claimed by {claimant.mention}!",
            color=0xff9900
        )
        await ctx.send(embed=embed)
        return
    
    # Claim ticket
    ticket["claimed_by"] = ctx.author.id
    ticket["claimed_at"] = datetime.now().isoformat()
    save_tickets(tickets)
    
    embed = discord.Embed(
        title="✅ Ticket Claimed",
        description=f"{ctx.author.mention} has claimed this ticket",
        color=0x00ff00
    )
    await ctx.send(embed=embed)

@bot.command()
async def transcript(ctx):
    """Get transcript of current ticket (staff only)"""
    if not is_staff(ctx.author):
        embed = discord.Embed(
            title="❌ Permission Denied",
            description="Only staff can get transcripts!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    if not ctx.channel.name.startswith("ticket-"):
        embed = discord.Embed(
            title="❌ Error",
            description="This is not a ticket channel!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    channel_id = str(ctx.channel.id)
    ticket = tickets.get(channel_id)
    
    if not ticket:
        embed = discord.Embed(
            title="❌ Error",
            description="Ticket not found!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    user = ctx.guild.get_member(ticket["user_id"])
    
    await ctx.send("📄 Generating transcript...")
    
    try:
        transcript_file = await generate_transcript(
            ctx.channel, 
            ticket, 
            user
        )
        
        with open(transcript_file, "rb") as f:
            await ctx.author.send(
                f"📄 Transcript for Ticket #{ticket['ticket_num']}",
                file=discord.File(f, f"ticket_{ticket['ticket_num']}_transcript.html")
            )
        embed = discord.Embed(
            title="✅ Transcript Sent",
            description="Check your DMs for the HTML transcript!",
            color=0x00ff00
        )
        await ctx.send(embed=embed)
    except Exception as e:
        print(f"Transcript error: {e}")
        embed = discord.Embed(
            title="❌ Transcript Error",
            description="Could not generate transcript. Please try again.",
            color=0xff0000
        )
        await ctx.send(embed=embed)
    finally:
        # Clean up file
        if os.path.exists(transcript_file):
            os.remove(transcript_file)

@bot.command()
async def close(ctx):
    """Close current ticket"""
    if not ctx.channel.name.startswith("ticket-"):
        embed = discord.Embed(
            title="❌ Error",
            description="This is not a ticket channel!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    channel_id = str(ctx.channel.id)
    ticket = tickets.get(channel_id)
    
    if not ticket:
        embed = discord.Embed(
            title="❌ Error",
            description="Ticket not found!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    user = ctx.guild.get_member(ticket["user_id"])
    
    # Check permissions
    if not is_staff(ctx.author) and ctx.author.id != ticket["user_id"]:
        embed = discord.Embed(
            title="❌ Permission Denied",
            description="You can't close this ticket!",
            color=0xff0000
        )
        await ctx.send(embed=embed)
        return
    
    try:
        # Generate transcript
        transcript_file = await generate_transcript(
            ctx.channel, 
            ticket, 
            user
        )
        
        # Update ticket status
        ticket["status"] = "closed"
        ticket["closed_by"] = ctx.author.id
        ticket["closed_at"] = datetime.now().isoformat()
        save_tickets(tickets)
        
        # Send closing message
        embed = discord.Embed(
            title="🔒 Ticket Closed",
            description=f"Closed by {ctx.author.mention}\n\n**Transcript has been saved.**",
            color=0xff0000
        )
        embed.set_footer(text="Channel will be deleted in 10 seconds")
        
        await ctx.send(embed=embed)
        
        # Send transcript to staff
        if is_staff(ctx.author):
            try:
                with open(transcript_file, "rb") as f:
                    await ctx.author.send(
                        f"📄 Transcript for Ticket #{ticket['ticket_num']}",
                        file=discord.File(f, f"ticket_{ticket['ticket_num']}_transcript.html")
                    )
            except:
                pass
        
        # Send transcript to ticket creator
        if user and user.id != ctx.author.id:
            try:
                with open(transcript_file, "rb") as f:
                    await user.send(
                        f"📄 Transcript for your Ticket #{ticket['ticket_num']}",
                        file=discord.File(f, f"ticket_{ticket['ticket_num']}_transcript.html")
                    )
            except:
                pass
        
        # Clean up file
        if os.path.exists(transcript_file):
            os.remove(transcript_file)
        
    except Exception as e:
        print(f"Close error: {e}")
        error_embed = discord.Embed(
            title="⚠️ Transcript Error",
            description="Could not generate transcript. Ticket will still be closed.",
            color=0xff9900
        )
        await ctx.send(embed=error_embed)
        
        # Still update ticket status
        ticket["status"] = "closed"
        ticket["closed_by"] = ctx.author.id
        ticket["closed_at"] = datetime.now().isoformat()
        save_tickets(tickets)
    
    # Delete channel after delay
    await asyncio.sleep(10)
    await ctx.channel.delete()

@bot.command()
async def panel(ctx):
    """Send the main panel"""
    await send_main_panel(ctx)

@bot.command()
async def forum(ctx):
    """Show forum statistics"""
    active_questions = [q for q in forum_data.get("questions", []) if q.get("status") == "open"]
    total_questions = len(forum_data.get("questions", []))
    
    embed = discord.Embed(
        title="❓ Forum Statistics",
        color=0x5865F2
    )
    
    embed.add_field(name="Total Questions", value=total_questions, inline=True)
    embed.add_field(name="Active Questions", value=len(active_questions), inline=True)
    embed.add_field(name="Solved Questions", value=total_questions - len(active_questions), inline=True)
    
    if active_questions:
        embed.add_field(
            name="Recent Questions",
            value="\n".join([f"#{q['id']}: {q['title'][:50]}" + ("..." if len(q['title']) > 50 else "") for q in active_questions[:3]]),
            inline=False
        )
    
    embed.add_field(
        name="Commands",
        value="`!ask` - Ask question\n`!answer [id]` - Answer question\n`!solve [id]` - Mark as solved\n`!faq` - Add FAQ",
        inline=False
    )
    
    embed.set_footer(text="Made by Muaz Raheel")
    
    await ctx.send(embed=embed)

@bot.command()
async def help(ctx):
    """Show help menu"""
    embed = discord.Embed(
        title="🎫 Aurora RPG Support",
        color=0x5865F2
    )
    
    embed.add_field(
        name="👑 **How to Play:**",
        value="1.Use `!ip` to get server IP\n3. Connect via PC or Mobile\n4. Enjoy Aurora RPG! or visit <#1451318429767307456> for more info",
        inline=False
    )
    
    embed.add_field(
        name="🎫 **Ticket Commands:**",
        value="Go to <#1449702345624522802> to crreate a ticket",
        inline=False
    )
    embed.set_footer(text="Aurora RPG Support")
    
    await ctx.send(embed=embed)

@bot.command()
async def stats(ctx):
    """Show statistics"""
    open_tickets = sum(1 for ticket in tickets.values() if ticket.get("status") == "open")
    total_tickets = len(tickets)
    
    active_questions = [q for q in forum_data.get("questions", []) if q.get("status") == "open"]
    total_questions = len(forum_data.get("questions", []))
    
    embed = discord.Embed(
        title="📊 System Statistics",
        color=0x5865F2
    )
    
    embed.add_field(name="🎫 **Tickets**", value="▬▬▬▬▬▬▬▬▬", inline=False)
    embed.add_field(name="Total Tickets", value=total_tickets, inline=True)
    embed.add_field(name="Open Tickets", value=open_tickets, inline=True)
    embed.add_field(name="Closed Tickets", value=total_tickets - open_tickets, inline=True)
    
    embed.add_field(name="❓ **Forum**", value="▬▬▬▬▬▬▬▬▬", inline=False)
    embed.add_field(name="Total Questions", value=total_questions, inline=True)
    embed.add_field(name="Active Questions", value=len(active_questions), inline=True)
    embed.add_field(name="Solved Questions", value=total_questions - len(active_questions), inline=True)
    
    if tickets:
        types = {}
        for ticket in tickets.values():
            ttype = ticket.get("ticket_type", "Unknown")
            types[ttype] = types.get(ttype, 0) + 1
        
        most_common = max(types.items(), key=lambda x: x[1])
        embed.add_field(name="Most Common Ticket", value=f"{most_common[0]}: {most_common[1]}", inline=False)
    
    embed.set_footer(text="Made by Muaz Raheel")
    
    await ctx.send(embed=embed)

# Run the bot
if __name__ == "__main__":
    bot.run("MTQzNjU5NTM1MTcyMDE2NTUwMg.GKsP4d.q1dlmQh7fQtHHkVmdrJp6Eog7qhj_-pmnYmuio")