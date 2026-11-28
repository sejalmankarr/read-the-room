# 🧠 Read The Room

*It's not always about what you say, sometimes it's about how you say it.*

So, this is **Read The Room**, a little project where I'm exploring how AI can understand the sentiment behind text.

The idea is pretty simple: you give it a piece of text, and it tries to figure out whether the sentiment is Positive, Negative, or Neutral.

I'm using NLP and a RoBERTa model to make this happen, with Django handling the web application.

## ✨ What does it do?

- Takes text as input.
- Analyzes its sentiment.
- Classifies it as Positive, Negative, or Neutral.
- Uses a RoBERTa-based model for sentiment classification.

## 🛠️ What I'm using

- **Python** – because that's where most of my AI/ML experiments begin.
- **Django** – for building the web application.
- **NLP** – to make sense of human language.
- **RoBERTa** – the model doing the sentiment classification.
- **Hugging Face Transformers** – for working with the model.

## 🚀 Running it locally

Want to try it out? Here's how to get it running.

**1. Clone the repository**

```bash
git clone https://github.com/sejalmankarr/read-the-room.git
```

**2. Enter the project folder**

```bash
cd read-the-room
```

**3. Create a virtual environment**

```bash
python -m venv venv
```

**4. Activate it (Windows)**

```bash
venv\Scripts\activate
```

**5. Install the dependencies**

```bash
pip install -r requirements.txt
```

**6. Run migrations**

```bash
python manage.py migrate
```

**7. Start the server**

```bash
python manage.py runserver
```

Now head over to `http://127.0.0.1:8000/` and check it out!

## 🧪 Why did I make this?

Well, this actually started as an assignment for my NLP class. I wanted to try building something with the concepts we were learning instead of just keeping everything limited to theory.

And that's pretty much how Read The Room happened. It was a chance to experiment with NLP, work with a pre-trained model, and get a little hands-on experience with Django.

## 🔮 What's next?

There are still things I'd love to experiment with:

- Making the analysis more detailed.
- Exploring emotion detection beyond just positive and negative sentiment.
- Improving the UI.
- Trying out different NLP models.

Basically, there's still a lot to learn and experiment with.

## 👩‍💻 A little about me

I'm Sejal, a BTech AI/ML student who's constantly learning, experimenting, breaking things, and occasionally figuring out how to fix them.

[GitHub](https://github.com/sejalmankarr)

---

**Still learning, still experimenting. Thanks for stopping by!** 🧀
