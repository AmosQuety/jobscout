const axios = require('axios');

async function testFetch() {
  try {
    const res = await axios.get('http://localhost:5000/api/v1/jobs');
    console.log('Status:', res.status);
    console.log('Jobs returned:', res.data.jobs.length);
    console.log('First job:', res.data.jobs[0].title);
  } catch (err) {
    console.error('Error fetching jobs:', err.message);
  }
}

testFetch();
